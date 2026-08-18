from typing import Optional

from ..engine.extraction import ExtractionEngine
from ..engine.graph import DialogueGraph
from ..services.conversation_store import ConversationStore
from ..voice.websocket_manager import WebSocketManager


# Singletons for DialogueGraph and ConversationStore
_conversation_store: Optional[ConversationStore] = None
_dialogue_graph: Optional[DialogueGraph] = None


def get_conversation_store() -> ConversationStore:
    """Dependency provider for the global ConversationStore instance.

    Returns:
        The singleton ConversationStore instance.
    """
    global _conversation_store
    if _conversation_store is None:
        _conversation_store = ConversationStore()
    return _conversation_store


def get_dialogue_graph() -> DialogueGraph:
    """Dependency provider for the global DialogueGraph orchestration instance.

    The LLM provider is selected at startup via ``settings.LLM_PROVIDER``.
    Switching providers requires only a change to the environment / .env file —
    no code changes are needed.

    Returns:
        The singleton DialogueGraph instance.
    """
    global _dialogue_graph
    if _dialogue_graph is None:
        from ..core.config import settings # import settings instance created at the config
        from ..engine.generation import GenerationEngine
        from ..llm.factory import LLMFactory

        # Single LLM client instance shared by both engines
        llm = LLMFactory.create(settings)

        extraction_engine = ExtractionEngine(llm=llm)
        response_generator = GenerationEngine(llm=llm)

        _dialogue_graph = DialogueGraph(
            extraction_engine=extraction_engine,
            response_generator=response_generator,
            confidence_threshold=0.7,
        )
    return _dialogue_graph


def get_websocket_manager() -> WebSocketManager:
    """Dependency provider for WebSocketManager with concrete voice pipeline dependencies."""
    from uuid import UUID
    from ..core.models import ConversationState
    from ..voice.providers.deepgram_stt import DeepgramSTT
    from ..voice.providers.sarvam_tts import SarvamTTS
    from ..voice.pipeline import VoicePipeline

    graph = get_dialogue_graph()
    store = get_conversation_store()

    def pipeline_factory(session_id: UUID, language: str) -> VoicePipeline:
        # Seed the store so the pipeline can retrieve state during dialogue turns.
        # The WebSocket manager generates a fresh UUID per connection; without this
        # store.create() call, pipeline._run_dialogue_turn() finds state=None and
        # silently skips TTS synthesis.
        store.create(ConversationState(session_id=session_id))

        # Construct fresh, stateless providers for each session
        stt = DeepgramSTT(language=language)
        tts = SarvamTTS()
        return VoicePipeline(
            stt=stt,
            tts=tts,
            dialogue=graph,
            store=store,
            session_id=session_id,
            language=language,
        )

    return WebSocketManager(pipeline_factory=pipeline_factory)
