"""
API connector service for REST, GraphQL, and SOAP integrations.
"""
import asyncio
from typing import Any, Dict, List, Optional
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

logger = structlog.get_logger()


class APIConnector:
    """Service for extracting data from APIs."""

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize API connector.

        Args:
            config: API configuration including:
                - url: API endpoint URL
                - method: HTTP method (GET, POST, etc.)
                - headers: Request headers
                - auth_type: Authentication type (none, basic, bearer, oauth2, api_key)
                - auth_config: Authentication configuration
                - params: Query parameters
                - body: Request body
                - pagination: Pagination configuration
                - rate_limit: Rate limiting configuration
        """
        self.config = config
        self.url = config.get("url")
        self.method = config.get("method", "GET").upper()
        self.headers = config.get("headers", {})
        self.params = config.get("params", {})
        self.body = config.get("body")
        self.auth_type = config.get("auth_type", "none")
        self.auth_config = config.get("auth_config", {})
        self.pagination = config.get("pagination", {})
        self.rate_limit = config.get("rate_limit", {})

        self._session = None

    async def extract(self) -> Dict[str, Any]:
        """
        Extract data from API.

        Returns:
            Dictionary containing extracted data
        """
        import httpx

        all_data = []
        page = 1
        total_pages = None

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                self._session = client

                # Set up authentication
                auth_headers = await self._get_auth_headers()
                headers = {**self.headers, **auth_headers}

                while True:
                    # Apply pagination
                    params = self._apply_pagination(self.params.copy(), page)

                    # Make request with retry
                    response = await self._make_request(
                        client, self.url, self.method,
                        headers, params, self.body
                    )

                    # Parse response
                    data = response.json()

                    # Extract records from response
                    records = self._extract_records(data)
                    all_data.extend(records)

                    # Check pagination
                    if self.pagination:
                        total_pages = self._get_total_pages(data)
                        if total_pages and page >= total_pages:
                            break
                        if not records:
                            break
                        page += 1

                        # Apply rate limiting
                        if self.rate_limit:
                            await self._apply_rate_limit()
                    else:
                        break

            logger.info(
                "API extraction completed",
                url=self.url,
                total_records=len(all_data),
                pages_fetched=page
            )

            return {
                "data": all_data,
                "total_records": len(all_data),
                "pages_fetched": page
            }

        except Exception as e:
            logger.error("API extraction failed", url=self.url, error=str(e))
            raise

    async def _get_auth_headers(self) -> Dict[str, str]:
        """
        Get authentication headers based on auth type.

        Returns:
            Authentication headers
        """
        if self.auth_type == "none":
            return {}

        elif self.auth_type == "basic":
            import base64
            credentials = f"{self.auth_config.get('username')}:{self.auth_config.get('password')}"
            encoded = base64.b64encode(credentials.encode()).decode()
            return {"Authorization": f"Basic {encoded}"}

        elif self.auth_type == "bearer":
            return {"Authorization": f"Bearer {self.auth_config.get('token')}"}

        elif self.auth_type == "api_key":
            key_name = self.auth_config.get("key_name", "X-API-Key")
            key_value = self.auth_config.get("key_value")
            location = self.auth_config.get("location", "header")

            if location == "header":
                return {key_name: key_value}
            # For query params, handled separately
            return {}

        elif self.auth_type == "oauth2":
            token = await self._get_oauth2_token()
            return {"Authorization": f"Bearer {token}"}

        return {}

    async def _get_oauth2_token(self) -> str:
        """
        Get OAuth2 access token.

        Returns:
            Access token
        """
        import httpx

        token_url = self.auth_config.get("token_url")
        client_id = self.auth_config.get("client_id")
        client_secret = self.auth_config.get("client_secret")
        scope = self.auth_config.get("scope", "")

        async with httpx.AsyncClient() as client:
            response = await client.post(
                token_url,
                data={
                    "grant_type": "client_credentials",
                    "client_id": client_id,
                    "client_secret": client_secret,
                    "scope": scope
                }
            )
            response.raise_for_status()
            return response.json()["access_token"]

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10)
    )
    async def _make_request(
        self,
        client,
        url: str,
        method: str,
        headers: Dict[str, str],
        params: Dict[str, Any],
        body: Optional[Any]
    ):
        """
        Make HTTP request with retry logic.

        Args:
            client: httpx client
            url: Request URL
            method: HTTP method
            headers: Request headers
            params: Query parameters
            body: Request body

        Returns:
            Response object
        """
        kwargs = {
            "headers": headers,
            "params": params
        }

        if body and method in ["POST", "PUT", "PATCH"]:
            if isinstance(body, dict):
                kwargs["json"] = body
            else:
                kwargs["content"] = body

        response = await client.request(method, url, **kwargs)
        response.raise_for_status()
        return response

    def _apply_pagination(
        self,
        params: Dict[str, Any],
        page: int
    ) -> Dict[str, Any]:
        """
        Apply pagination parameters.

        Args:
            params: Current parameters
            page: Current page number

        Returns:
            Updated parameters
        """
        if not self.pagination:
            return params

        style = self.pagination.get("style", "page")

        if style == "page":
            page_param = self.pagination.get("page_param", "page")
            size_param = self.pagination.get("size_param", "page_size")
            page_size = self.pagination.get("page_size", 100)
            params[page_param] = page
            params[size_param] = page_size

        elif style == "offset":
            offset_param = self.pagination.get("offset_param", "offset")
            limit_param = self.pagination.get("limit_param", "limit")
            page_size = self.pagination.get("page_size", 100)
            params[offset_param] = (page - 1) * page_size
            params[limit_param] = page_size

        elif style == "cursor":
            cursor_param = self.pagination.get("cursor_param", "cursor")
            cursor_value = self.pagination.get("_cursor_value")
            if cursor_value:
                params[cursor_param] = cursor_value

        return params

    def _extract_records(self, data: Any) -> List[Dict[str, Any]]:
        """
        Extract records from API response.

        Args:
            data: API response data

        Returns:
            List of records
        """
        if isinstance(data, list):
            return data

        # Navigate to data path
        data_path = self.config.get("data_path", "").split(".")
        result = data

        for key in data_path:
            if key and isinstance(result, dict):
                result = result.get(key, [])

        if isinstance(result, list):
            return result
        elif isinstance(result, dict):
            return [result]

        return []

    def _get_total_pages(self, data: Any) -> Optional[int]:
        """
        Get total pages from response.

        Args:
            data: API response data

        Returns:
            Total number of pages
        """
        if not self.pagination:
            return None

        total_path = self.pagination.get("total_path", "").split(".")
        result = data

        for key in total_path:
            if key and isinstance(result, dict):
                result = result.get(key)

        if isinstance(result, int):
            page_size = self.pagination.get("page_size", 100)
            return (result + page_size - 1) // page_size

        return None

    async def _apply_rate_limit(self):
        """Apply rate limiting between requests."""
        requests_per_second = self.rate_limit.get("requests_per_second", 10)
        delay = 1.0 / requests_per_second
        await asyncio.sleep(delay)


class GraphQLConnector(APIConnector):
    """Connector for GraphQL APIs."""

    async def extract(self) -> Dict[str, Any]:
        """Execute GraphQL query and extract data."""
        import httpx

        query = self.config.get("query")
        variables = self.config.get("variables", {})

        auth_headers = await self._get_auth_headers()
        headers = {**self.headers, **auth_headers, "Content-Type": "application/json"}

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                self.url,
                headers=headers,
                json={"query": query, "variables": variables}
            )
            response.raise_for_status()
            data = response.json()

        if "errors" in data:
            raise Exception(f"GraphQL errors: {data['errors']}")

        records = self._extract_records(data.get("data", {}))

        return {
            "data": records,
            "total_records": len(records)
        }
