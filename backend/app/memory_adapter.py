
class HindsightMemoryAdapter(LocalMemoryAdapter):
    """
    Hybrid memory adapter:
    - Stores memories in local SQLite.
    - Sends memories to Hindsight Cloud.
    - Retrieves and reflects using Hindsight Cloud.
    - Falls back to SQLite if remote operations fail.
    """

    def __init__(
        self,
        base_url: str,
        api_key: str,
        bank_id: str,
        db_path: Optional[str] = None,
    ):
        super().__init__(bank_id=bank_id, db_path=db_path)

        self.base_url = base_url
        self.api_key = api_key
        self._client = None
        self.mode = "local_fallback"

        self._init_remote_client()

    # --------------------------------------------------
    # CONNECTION CHECK
    # --------------------------------------------------
    def _is_server_reachable(self) -> bool:
        try:
            with httpx.Client(timeout=10.0) as probe:
                response = probe.get(self.base_url.rstrip("/"))

                # A 401 or 404 still confirms that the server responds.
                return response.status_code < 500

        except httpx.HTTPError as exc:
            logger.warning(
                "Hindsight server unreachable (%s). Using SQLite fallback.",
                type(exc).__name__,
            )
            return False

    # --------------------------------------------------
    # INITIALIZE HINDSIGHT CLOUD CLIENT
    # --------------------------------------------------
    def _init_remote_client(self) -> None:
        if not self.base_url.strip():
            logger.warning("Hindsight URL is empty. Using SQLite.")
            return

        try:
            from hindsight_client import Hindsight

            if not self._is_server_reachable():
                return

            kwargs = {
                "base_url": self.base_url,
                "api_key": self.api_key,
            }

            self._client = Hindsight(**kwargs)
            self.mode = "hindsight_live"

            logger.info(
                "Hindsight client initialized for bank: %s",
                self.bank_id,
            )

        except Exception as exc:
            logger.warning(
                "Hindsight initialization failed (%s). Using SQLite.",
                type(exc).__name__,
            )
            self._client = None
            self.mode = "local_fallback"

    # --------------------------------------------------
    # RETAIN: SAVE MEMORY TO HINDSIGHT + SQLITE
    # --------------------------------------------------
    def retain(
        self,
        memory_type: str,
        content: str,
        resource_name: Optional[str] = None,
        team: Optional[str] = None,
        workload_type: Optional[str] = None,
        tags: Optional[list[str]] = None,
        confidence: float = 0.80,
        evidence_count: int = 1,
    ) -> dict[str, Any]:

        # Always save locally first.
        local_rec = super().retain(
            memory_type=memory_type,
            content=content,
            resource_name=resource_name,
            team=team,
            workload_type=workload_type,
            tags=tags,
            confidence=confidence,
            evidence_count=evidence_count,
        )

        if self._client is not None:
            try:
                self._client.retain(
                    bank_id=self.bank_id,
                    content=f"[{memory_type.upper()}] {content}",
                    tags=tags or [],
                )

                with get_conn(self.db_path) as conn:
                    conn.execute(
                        """
                        UPDATE memories
                        SET adapter_source = 'hindsight'
                        WHERE id = ?
                        """,
                        (local_rec["id"],),
                    )

                local_rec["adapter_source"] = "hindsight"

            except Exception as exc:
                logger.warning(
                    "Hindsight retain failed (%s). Memory remains in SQLite.",
                    type(exc).__name__,
                )

        return local_rec

    # --------------------------------------------------
    # RECALL: RETRIEVE MEMORIES FROM HINDSIGHT CLOUD
    # --------------------------------------------------
    def recall(
        self,
        query: str,
        memory_types: Optional[list[str]] = None,
        team: Optional[str] = None,
        resource_name: Optional[str] = None,
        limit: int = 8,
    ) -> list[dict[str, Any]]:

        if self._client is not None:
            try:
                response = self._client.recall(
                    bank_id=self.bank_id,
                    query=query,
                    budget="mid",
                )

                memories = []

                for item in response.results[:limit]:
                    memories.append({
                        "id": getattr(item, "id", None),
                        "content": item.text,
                        "memory_type": getattr(item, "type", "unknown"),
                        "tags": getattr(item, "tags", []) or [],
                        "confidence": 0.80,
                        "evidence_count": 1,
                        "adapter_source": "hindsight",
                        "relevance_score": 1.0,
                    })

                return memories

            except Exception as exc:
                logger.warning(
                    "Hindsight recall failed (%s). Using SQLite fallback.",
                    type(exc).__name__,
                )

        # Local fallback
        return super().recall(
            query=query,
            memory_types=memory_types,
            team=team,
            resource_name=resource_name,
            limit=limit,
        )

    # --------------------------------------------------
    # REFLECT: AI-POWERED MEMORY REASONING
    # --------------------------------------------------
    def reflect(self, query: str) -> dict[str, Any]:

        if self._client is not None:
            try:
                remote = self._client.reflect(
                    bank_id=self.bank_id,
                    query=query,
                    budget="high",
                )

                base = super().reflect(query)

                base["adapter_mode"] = "hindsight_live"
                base["synthesis"] = remote.text

                return base

            except Exception as exc:
                logger.warning(
                    "Hindsight reflect failed (%s). Using SQLite fallback.",
                    type(exc).__name__,
                )

        return super().reflect(query)
