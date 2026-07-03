from typing import Dict, Optional
from uuid import UUID

from ..core.models import ConversationState


class ConversationStore:
    """An in-memory store for ConversationState sessions.

    This store holds conversation states in memory, keyed by session_id.
    It adheres to immutability principles by returning deep copies of the states
    on retrieval and storing deep copies of the states on create and update.
    """

    def __init__(self) -> None:
        self._store: Dict[UUID, ConversationState] = {}

    def create(self, state: ConversationState) -> ConversationState:
        """Stores a new ConversationState.

        Args:
            state: The ConversationState to store.

        Returns:
            A deep copy of the stored ConversationState.

        Raises:
            ValueError: If a session with the same session_id already exists.
        """
        if state.session_id in self._store:
            raise ValueError(f"Session with ID {state.session_id} already exists.")

        # Store a deep copy to prevent external mutation
        self._store[state.session_id] = state.model_copy(deep=True)

        # Return a fresh deep copy to the caller
        return state.model_copy(deep=True)

    def retrieve(self, session_id: UUID) -> Optional[ConversationState]:
        """Retrieves a ConversationState by session_id.

        Args:
            session_id: The UUID of the session to retrieve.

        Returns:
            A deep copy of the retrieved ConversationState if found, else None.
        """
        state = self._store.get(session_id)
        if state is None:
            return None

        return state.model_copy(deep=True)

    def update(self, state: ConversationState) -> ConversationState:
        """Updates an existing ConversationState.

        Args:
            state: The updated ConversationState.

        Returns:
            A deep copy of the updated ConversationState.

        Raises:
            KeyError: If the session_id does not exist in the store.
        """
        if state.session_id not in self._store:
            raise KeyError(f"Session with ID {state.session_id} not found.")

        # Overwrite with a new deep copy
        self._store[state.session_id] = state.model_copy(deep=True)

        # Return a fresh deep copy to the caller
        return state.model_copy(deep=True)

    def delete(self, session_id: UUID) -> bool:
        """Deletes a ConversationState by session_id.

        Args:
            session_id: The UUID of the session to delete.

        Returns:
            True if the session was successfully deleted, False if not found.
        """
        if session_id in self._store:
            del self._store[session_id]
            return True
        return False
