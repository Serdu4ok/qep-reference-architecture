from typing import Any, Dict, Optional


class Payload:
    """
    Pairs an HTTP method + path with its JSON body / query params.

    Build one via a domain {Domain}Payload class rather than
    constructing it inline in an *API class.
    """

    def __init__(
        self,
        method: str,
        path: str,
        json: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
    ) -> None:
        self.method = method
        self.path = path
        self.json = json
        self.params = params

    def __repr__(self) -> str:
        return (
            f"Payload({self.method!r}, {self.path!r}, "
            f"json={self.json!r}, params={self.params!r})"
        )
