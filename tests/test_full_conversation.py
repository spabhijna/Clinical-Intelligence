import asyncio
import os
import threading
from datetime import datetime, timezone

# Ensure .env is loaded if available so real keys take precedence
try:
    import dotenv

    dotenv.load_dotenv()
except ImportError:
    pass

# Ensure the mock environment variables are set before any settings import triggers validation
os.environ.setdefault("GEMINI_API_KEY", "mock_gemini_api_key")
os.environ.setdefault("DEEPGRAM_API_KEY", "mock_deepgram_api_key")
os.environ.setdefault("SARVAM_API_KEY", "mock_sarvam_key")

from fastapi.testclient import TestClient

from src.api.dependencies import get_conversation_store, get_dialogue_graph
from src.api.main import app
from src.core.config import settings
from src.engine.extraction import ExtractionEngine
from src.engine.generation import GenerationEngine
from src.engine.graph import DialogueGraph
from src.llm.factory import LLMFactory


# Define async execute turn to properly await asynchronous extraction and generation steps
async def async_execute_turn(
    self,
    message,
    state,
    user_accepted_review=None,
    explicit_emergency=False,
):
    # Re-bind a fresh LLMClient to avoid closed event-loop issues in threaded test context
    fresh_llm = LLMFactory.create(settings)
    self.extraction_engine._llm = fresh_llm
    self.response_generator._llm = fresh_llm

    # Node 1: Async Extraction
    from src.engine.extraction import ExtractionResult

    try:
        extraction_result = await self.extraction_engine.extract(message, state)
    except Exception as exc:
        print(f"\n[ERROR] Extraction failed: {exc}")
        extraction_result = ExtractionResult(
            extracted_data={},
            is_correction=False,
            is_off_topic=False,
            confidence=0.0,
        )

    # Node 2: Update MedicalState
    state_updated = self._node_state_update(state, extraction_result)

    # Node 3: Validation
    state_validated = self._node_validation(state_updated)

    # Node 4: Reasoning
    state_reasoned, intent, field = self._node_reasoning(
        state_validated,
        extraction_result=extraction_result,
        user_accepted_review=user_accepted_review,
        explicit_emergency=explicit_emergency,
    )

    # Node 5: Async Response Generation
    try:
        spoken_response, final_state = await self.response_generator.generate(
            state_reasoned, intent, field
        )
    except Exception as exc:
        print(f"\n[ERROR] Generation failed: {exc}")
        fallback = (
            "I'm sorry, I had trouble understanding. Could you please repeat that?"
        )
        final_state = state_reasoned.model_copy(deep=True)
        final_state.dialogue_state.current_question = fallback
        spoken_response = fallback

    return final_state, intent, field, spoken_response


_bg_loop = None
_bg_thread = None


def start_background_loop():
    global _bg_loop, _bg_thread
    _bg_loop = asyncio.new_event_loop()
    _bg_thread = threading.Thread(target=_bg_loop.run_forever, daemon=True)
    _bg_thread.start()


# Synchronous wrapper to bridge the sync FastAPI router calling convention with our async orchestration
def sync_execute_turn(
    self,
    message,
    state,
    user_accepted_review=None,
    explicit_emergency=False,
):
    global _bg_loop
    if _bg_loop is None:
        start_background_loop()

    future = asyncio.run_coroutine_threadsafe(
        self.async_execute_turn(
            message, state, user_accepted_review, explicit_emergency
        ),
        _bg_loop,
    )
    return future.result()


def test_realistic_multiturn_consultation():
    """End-to-end integration test simulating a full patient intake session.

    Runs a realistic multi-turn dialogue using the FastAPI test client.
    Overrides dependencies to integrate the real Generation and Extraction engines.
    """
    # 1. Instantiate the real production engines using the configured LLM provider
    llm = LLMFactory.create(settings)
    extraction_engine = ExtractionEngine(llm=llm)
    generation_engine = GenerationEngine(llm=llm)
    dialogue_graph = DialogueGraph(
        extraction_engine=extraction_engine,
        response_generator=generation_engine,
        confidence_threshold=0.7,
    )

    # Attach patched async methods dynamically to avoid modifying production graph files
    dialogue_graph.async_execute_turn = async_execute_turn.__get__(
        dialogue_graph, DialogueGraph
    )
    dialogue_graph.execute_turn = sync_execute_turn.__get__(
        dialogue_graph, DialogueGraph
    )

    # 2. Configure FastAPI dependency override to use the real engine stack
    app.dependency_overrides[get_dialogue_graph] = lambda: dialogue_graph

    client = TestClient(app)
    store = get_conversation_store()

    print("\n" + "=" * 80)
    print("STARTING END-TO-END CLINICAL INTAKE INTEGRATION TEST")
    print("=" * 80)

    # Step 1: Start the session
    print("\n[Step 1] Starting session...")
    start_payload = {"patient_id": "PT-4829", "initial_language": "en"}
    start_resp = client.post("/api/v1/session/start", json=start_payload)
    assert start_resp.status_code == 201

    start_data = start_resp.json()
    session_id = start_data["session_id"]
    print(f"Session Created. ID: {session_id}")
    print(f"Initial Stage: {start_data['initial_stage']}")
    print(f'Agent greeting: "{start_data["greeting_text"]}"')
    print("-" * 80)

    # Simulated patient utterances for a multi-turn consultation
    patient_turns = [
        "My name is John Doe.",
        "I am 45 years old and I am a male.",
        "I have had a sudden sharp chest pain for the last two hours.",
        "The pain is located right in the center of my chest, and it feels very severe.",
        "No, I don't smoke, I drink alcohol occasionally, and I am a software engineer.",
    ]

    # Convert string session_id to UUID for store retrieval
    from uuid import UUID

    session_id_uuid = UUID(session_id)

    # Process turns sequentially
    for idx, utterance in enumerate(patient_turns, start=1):
        print(f'\n[Turn {idx}] Patient Message: "{utterance}"')

        # Send message via HTTP endpoint
        msg_payload = {
            "session_id": session_id,
            "message": {
                "text": utterance,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "language": "en",
                "confidence": 0.98,
            },
        }

        # Call Endpoint with automatic retry to handle Gemini API rate limits (429 Resource Exhausted)
        import time

        for attempt in range(6):
            response = client.post("/api/v1/session/message", json=msg_payload)
            if response.status_code == 200:
                break
            print(
                f"  [Warning] Received status code {response.status_code}. Rate limit or temporary error. Retrying in 15 seconds... (Attempt {attempt + 1}/6)"
            )
            time.sleep(15.0)

        assert response.status_code == 200
        res_data = response.json()

        # Retrieve the updated state from the store to print internal details
        state = store.retrieve(session_id_uuid)
        assert state is not None

        # Print Extraction state details
        print("\n--- Extracted Clinical Information (Cumulative) ---")
        medical = state.medical_state
        print(
            f"Patient Info: Name={medical.patient_info.name}, Age={medical.patient_info.age}, Gender={medical.patient_info.gender}"
        )
        if medical.chief_complaint:
            cc = medical.chief_complaint
            print(
                f"Chief Complaint: Complaint={cc.complaint}, Location={cc.location}, Duration={cc.duration}, Severity={cc.severity}"
            )
        if medical.symptoms:
            print("Symptoms:")
            for s in medical.symptoms:
                print(f"  - {s.name} (Present: {s.present}, Severity: {s.severity})")
        if medical.lifestyle:
            print(
                f"Lifestyle: Smoking={medical.lifestyle.smoking}, Alcohol={medical.lifestyle.alcohol}, Occupation={medical.lifestyle.occupation}"
            )

        # Print Routing / Validation Decision
        print("\n--- Dialogue Router & Validator ---")
        print(f"Current Stage: {res_data['current_stage']}")
        print(f"Next Target Field: {res_data['next_field_to_collect']}")
        print(f"Validation Status: Is Complete? {state.validation_state.is_complete}")
        if state.validation_state.red_flags:
            print("RED FLAGS DETECTED:")
            for flag in state.validation_state.red_flags:
                print(f"  [ALERT] {flag}")

        # Print Response details
        print(f'\nAgent response: "{res_data["spoken_response"]}"')
        print(f"Should End Session? {res_data['should_end_session']}")
        print("-" * 80)

    # Step 3: End the session and check summary
    print("\n[Step 3] Ending session...")
    end_payload = {"session_id": session_id}
    end_resp = client.post("/api/v1/session/end", json=end_payload)
    assert end_resp.status_code == 200
    end_data = end_resp.json()

    print("\n" + "=" * 80)
    print("FINAL CONSULTATION SUMMARY FOR PHYSICIAN")
    print("=" * 80)
    print(f"Session ID: {end_data['session_id']}")
    print(f"Intake Completed? {end_data['is_complete']}")
    if end_data["red_flags"]:
        print("RED FLAGS IDENTIFIED:")
        for flag in end_data["red_flags"]:
            print(f"  - {flag}")

    summary = end_data["summary"]
    if summary:
        print("\nSUMMARY DETAILS:")
        print(f"Chief Complaint: {summary['chief_complaint']}")
        print(
            f"Symptoms: {', '.join(summary['symptoms']) if summary['symptoms'] else 'None reported'}"
        )
        print(
            f"Medications: {', '.join(summary['medications']) if summary['medications'] else 'None reported'}"
        )
        print(
            f"Allergies: {', '.join(summary['allergies']) if summary['allergies'] else 'None reported'}"
        )
        print(
            f"Past History: {', '.join(summary['past_history']) if summary['past_history'] else 'None reported'}"
        )
        print(f"Clinical Narrative:\n{summary['summary']}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    test_realistic_multiturn_consultation()
