"""Async Supabase PostgREST, RPC, Auth, and Storage client."""

from typing import Any, Dict, List, Optional

import httpx
from fastapi import HTTPException, status

from app.core.config import Settings


class SupabaseClient:
    """Thin async wrapper around Supabase REST, RPC, Auth, and Storage APIs.

    Prefers user-scoped JWT forwarding so PostgreSQL Row Level Security (RLS)
    remains the authoritative enforcement boundary for user operations.
    Elevated secret key access is strictly opt-in for narrow server-side operations.
    """

    def __init__(self, settings: Settings, http_client: Optional[httpx.AsyncClient] = None) -> None:
        self.settings = settings
        self._owns_client = http_client is None
        self.http = http_client or httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=5.0),
            limits=httpx.Limits(max_connections=100, max_keepalive_connections=20),
        )

    async def close(self) -> None:
        if self._owns_client:
            await self.http.aclose()

    def _headers(
        self,
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
        prefer: Optional[str] = None,
    ) -> Dict[str, str]:
        if use_service_role:
            if not self.settings.has_service_role:
                raise HTTPException(
                    status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                    detail={
                        "code": "service_role_unconfigured",
                        "message": "Elevated server credentials are not configured.",
                    },
                )
            api_key = self.settings.supabase_secret_key
            bearer = self.settings.supabase_secret_key
        else:
            api_key = self.settings.supabase_publishable_key
            bearer = user_jwt or self.settings.supabase_publishable_key

        headers = {
            "apikey": api_key,
            "Authorization": f"Bearer {bearer}",
            "Content-Type": "application/json",
        }
        if prefer:
            headers["Prefer"] = prefer
        return headers

    def _handle_response(self, resp: httpx.Response) -> Any:
        if resp.status_code >= 400:
            try:
                err_body = resp.json()
                message = err_body.get("message") or err_body.get("error_description") or "Database request failed."
                code = err_body.get("code") or "supabase_error"
            except Exception:
                message = "Database request failed."
                code = "supabase_error"

            mapped_status = resp.status_code if resp.status_code in {400, 401, 403, 404, 409, 422} else 502
            raise HTTPException(
                status_code=mapped_status,
                detail={"code": str(code), "message": str(message)},
            )
        if not resp.content:
            return None
        return resp.json()

    async def select(
        self,
        table: str,
        *,
        columns: str = "*",
        filters: Optional[Dict[str, str]] = None,
        order: Optional[str] = None,
        limit: Optional[int] = None,
        offset: Optional[int] = None,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
        single: bool = False,
    ) -> Any:
        params: Dict[str, Any] = {"select": columns}
        if filters:
            params.update(filters)
        if order:
            params["order"] = order
        if limit is not None:
            params["limit"] = str(limit)
        if offset is not None:
            params["offset"] = str(offset)

        prefer = "return=representation"
        headers = self._headers(user_jwt=user_jwt, use_service_role=use_service_role, prefer=prefer)
        if single:
            headers["Accept"] = "application/vnd.pgrst.object+json"

        resp = await self.http.get(
            f"{self.settings.supabase_url}/rest/v1/{table}",
            params=params,
            headers=headers,
        )
        if single and resp.status_code == 406:
            return None
        return self._handle_response(resp)

    async def insert(
        self,
        table: str,
        payload: Dict[str, Any] | List[Dict[str, Any]],
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
        upsert: bool = False,
        on_conflict: Optional[str] = None,
    ) -> Any:
        prefer = "return=representation"
        if upsert:
            prefer = "resolution=merge-duplicates,return=representation"
        params: Dict[str, str] = {}
        if on_conflict:
            params["on_conflict"] = on_conflict

        resp = await self.http.post(
            f"{self.settings.supabase_url}/rest/v1/{table}",
            params=params,
            json=payload,
            headers=self._headers(user_jwt=user_jwt, use_service_role=use_service_role, prefer=prefer),
        )
        return self._handle_response(resp)

    async def update(
        self,
        table: str,
        filters: Dict[str, str],
        payload: Dict[str, Any],
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Any:
        resp = await self.http.patch(
            f"{self.settings.supabase_url}/rest/v1/{table}",
            params=filters,
            json=payload,
            headers=self._headers(
                user_jwt=user_jwt,
                use_service_role=use_service_role,
                prefer="return=representation",
            ),
        )
        return self._handle_response(resp)

    async def delete(
        self,
        table: str,
        filters: Dict[str, str],
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Any:
        resp = await self.http.delete(
            f"{self.settings.supabase_url}/rest/v1/{table}",
            params=filters,
            headers=self._headers(
                user_jwt=user_jwt,
                use_service_role=use_service_role,
                prefer="return=representation",
            ),
        )
        return self._handle_response(resp)

    async def rpc(
        self,
        fn_name: str,
        payload: Optional[Dict[str, Any]] = None,
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Any:
        resp = await self.http.post(
            f"{self.settings.supabase_url}/rest/v1/rpc/{fn_name}",
            json=payload or {},
            headers=self._headers(user_jwt=user_jwt, use_service_role=use_service_role),
        )
        return self._handle_response(resp)

    async def create_signed_upload_url(
        self,
        bucket: str,
        object_path: str,
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Dict[str, Any]:
        resp = await self.http.post(
            f"{self.settings.supabase_url}/storage/v1/object/upload/sign/{bucket}/{object_path}",
            json={},
            headers=self._headers(user_jwt=user_jwt, use_service_role=use_service_role),
        )
        return self._handle_response(resp)

    async def create_signed_download_url(
        self,
        bucket: str,
        object_path: str,
        expires_in: int = 3600,
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Dict[str, Any]:
        resp = await self.http.post(
            f"{self.settings.supabase_url}/storage/v1/object/sign/{bucket}/{object_path}",
            json={"expiresIn": expires_in},
            headers=self._headers(user_jwt=user_jwt, use_service_role=use_service_role),
        )
        return self._handle_response(resp)

    async def delete_storage_object(
        self,
        bucket: str,
        object_paths: List[str],
        *,
        user_jwt: Optional[str] = None,
        use_service_role: bool = False,
    ) -> Any:
        resp = await self.http.delete(
            f"{self.settings.supabase_url}/storage/v1/object/{bucket}",
            json={"prefixes": object_paths},
            headers=self._headers(user_jwt=user_jwt, use_service_role=use_service_role),
        )
        return self._handle_response(resp)

    async def delete_auth_user(self, user_id: str) -> Any:
        """Delete user via Supabase Auth Admin API (requires service role)."""
        resp = await self.http.delete(
            f"{self.settings.supabase_url}/auth/v1/admin/users/{user_id}",
            headers=self._headers(use_service_role=True),
        )
        return self._handle_response(resp)

    async def health_ping(self) -> bool:
        try:
            resp = await self.http.get(
                f"{self.settings.supabase_url}/auth/v1/health",
                headers={"apikey": self.settings.supabase_publishable_key},
                timeout=5.0,
            )
            return resp.status_code < 500
        except httpx.HTTPError:
            return False
