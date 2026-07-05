# Graph Report - /Volumes/Code/Clinical-Intelligence  (2026-07-04)

## Corpus Check
- Corpus is ~30,121 words - fits in a single context window. You may not need a graph.

## Summary
- 550 nodes · 1182 edges · 55 communities (37 shown, 18 thin omitted)
- Extraction: 95% EXTRACTED · 5% INFERRED · 0% AMBIGUOUS · INFERRED: 64 edges (avg confidence: 0.57)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- [[_COMMUNITY_Voice Pipeline|Voice Pipeline]]
- [[_COMMUNITY_Data Extraction|Data Extraction]]
- [[_COMMUNITY_Summary Generation|Summary Generation]]
- [[_COMMUNITY_Summary Generation|Summary Generation]]
- [[_COMMUNITY_WebSocket Management|WebSocket Management]]
- [[_COMMUNITY_Clinical Reasoning|Clinical Reasoning]]
- [[_COMMUNITY_Frontend Client|Frontend Client]]
- [[_COMMUNITY_Sarvam TTS|Sarvam TTS]]
- [[_COMMUNITY_Deepgram STT|Deepgram STT]]
- [[_COMMUNITY_Voice Pipeline|Voice Pipeline]]
- [[_COMMUNITY_WebSocket Management|WebSocket Management]]
- [[_COMMUNITY_WebSocket Management|WebSocket Management]]
- [[_COMMUNITY_Data Extraction|Data Extraction]]
- [[_COMMUNITY_Summary Generation|Summary Generation]]
- [[_COMMUNITY_Voice Pipeline|Voice Pipeline]]
- [[_COMMUNITY_API Routes|API Routes]]
- [[_COMMUNITY_Deepgram STT|Deepgram STT]]
- [[_COMMUNITY_Deepgram STT|Deepgram STT]]
- [[_COMMUNITY_WebSocket Management|WebSocket Management]]
- [[_COMMUNITY_WebSocket Management|WebSocket Management]]
- [[_COMMUNITY_Core Infrastructure|Core Infrastructure]]
- [[_COMMUNITY_Core Infrastructure|Core Infrastructure]]
- [[_COMMUNITY_Core Infrastructure|Core Infrastructure]]
- [[_COMMUNITY_Core Infrastructure|Core Infrastructure]]
- [[_COMMUNITY_Documentation|Documentation]]
- [[_COMMUNITY_Documentation|Documentation]]
- [[_COMMUNITY_Documentation|Documentation]]
- [[_COMMUNITY_Core Models|Core Models]]
- [[_COMMUNITY_Summary Generation|Summary Generation]]
- [[_COMMUNITY_Core Models|Core Models]]
- [[_COMMUNITY_Documentation|Documentation]]
- [[_COMMUNITY_Documentation|Documentation]]
- [[_COMMUNITY_Documentation|Documentation]]
- [[_COMMUNITY_Core Models|Core Models]]
- [[_COMMUNITY_Documentation|Documentation]]
- [[_COMMUNITY_Frontend Client|Frontend Client]]
- [[_COMMUNITY_Core Infrastructure|Core Infrastructure]]

## God Nodes (most connected - your core abstractions)
1. `ConversationState` - 40 edges
2. `VoicePipeline` - 28 edges
3. `DialogueGraph` - 24 edges
4. `DeepgramSTT` - 23 edges
5. `PatientMessage` - 22 edges
6. `ExtractionEngine` - 22 edges
7. `ActionIntent` - 22 edges
8. `AudioChunk` - 22 edges
9. `MedicalState` - 20 edges
10. `AudioSession` - 20 edges

## Surprising Connections (you probably didn't know these)
- `main()` --indirect_call--> `DialogueGraph`  [INFERRED]
  scripts/test_voice_pipeline.py → src/engine/graph.py
- `main()` --calls--> `ConversationState`  [EXTRACTED]
  scratch/test_generation_v2.py → src/core/models.py
- `test_sarvam()` --calls--> `SpeechRequest`  [EXTRACTED]
  scratch/test_sarvam_tts.py → src/voice/audio_models.py
- `main()` --calls--> `SpeechRequest`  [EXTRACTED]
  scripts/test_sarvam.py → src/voice/audio_models.py
- `stream_audio_file()` --calls--> `AudioChunk`  [EXTRACTED]
  scripts/test_voice_pipeline.py → src/voice/audio_models.py

## Import Cycles
- 1-file cycle: `src/llm/groq.py -> src/llm/groq.py`

## Hyperedges (group relationships)
- **Dialogue Processing Pipeline** — docs_02_architecture_dialogue_manager, docs_02_architecture_state_manager, docs_02_architecture_validator, docs_02_architecture_summary_generator [INFERRED 0.85]
- **Streaming Voice Pipeline Components** — docs_08_voice_component_design_websocket_manager, docs_08_voice_component_design_pipeline, docs_08_voice_component_design_deepgram_stt, docs_08_voice_component_design_sarvam_tts, docs_08_voice_component_design_audio_session [INFERRED 0.95]
- **Conversation State Components** — docs_04_data_models_conversationstate, docs_04_data_models_medicalstate, docs_04_data_models_dialoguestate, docs_04_data_models_validationstate [INFERRED 0.95]

## Communities (55 total, 18 thin omitted)

### Community 0 - "Voice Pipeline"
Cohesion: 0.07
Nodes (42): Any, Protocol, main(), main(), async_execute_turn(), Synchronous entrypoint for execute_turn that runs the coroutine on the backgroun, Start background event loop thread., Asynchronous version of DialogueGraph.execute_turn.      Awaits the async Extrac (+34 more)

### Community 1 - "Data Extraction"
Cohesion: 0.06
Nodes (37): Logger, main(), configure_logging(), get_logger(), Reusable logger factory for retrieving configured Logger instances.      Args:, Configures the standard Python logging configuration.      Sets up console loggi, Initialise the engine with a dependency-injected LLM client.          Args:, GenerationEngine (+29 more)

### Community 2 - "Summary Generation"
Cohesion: 0.05
Nodes (47): BaseModel, end_session(), health_check(), Finalizes the intake session, generates summary, and deletes the session., Returns the API health status., Initializes a new clinical intake session., Processes a patient utterance, updates state, and returns the next response., send_message() (+39 more)

### Community 3 - "Summary Generation"
Cohesion: 0.13
Nodes (25): Allergy, ChiefComplaint, Gender, Lifestyle, MedicalCondition, Medication, PatientInfo, Symptom (+17 more)

### Community 4 - "WebSocket Management"
Cohesion: 0.09
Nodes (26): Enum, ConditionStatus, Severity, AudioEncoding, Shared data models for the voice subsystem.  This module defines all Pydantic mo, Streaming-related state for one active WebSocket voice session.      Stores only, Lifecycle states of a single WebSocket voice session., Distinguishes Deepgram interim results from stable, final utterances. (+18 more)

### Community 5 - "Clinical Reasoning"
Cohesion: 0.12
Nodes (32): DialogueStage, DialogueState, MedicalState, ValidationState, detect_contradiction(), _detect_review_response(), find_next_incomplete_stage(), get_stage_fields_to_collect() (+24 more)

### Community 6 - "Frontend Client"
Cohesion: 0.12
Nodes (31): btnClearLog, btnConnect, btnDisconnect, btnStart, btnStop, connect(), disconnect(), float32ToPCM16() (+23 more)

### Community 7 - "Sarvam TTS"
Cohesion: 0.08
Nodes (13): BaseSettings, test_sarvam(), main(), Application configuration management using pydantic-settings.      Loads values, Settings, Sarvam AI Text-to-Speech provider wrapper.  This module implements the TextToSpe, Release any resources held by the TTS provider.          Note: The Sarvam TTS wr, Raised when the Sarvam TTS provider encounters an unrecoverable error. (+5 more)

### Community 8 - "Deepgram STT"
Cohesion: 0.10
Nodes (19): main(), Read transcript events from Deepgram and print them to stdout., receive_transcripts(), AudioChunk, A single binary audio frame received from the client over WebSocket.      Carrie, Forward a raw audio frame to the speech recognition service.          The pipeli, DeepgramSTT, DeepgramSTTError (+11 more)

### Community 9 - "Voice Pipeline"
Cohesion: 0.12
Nodes (20): ABC, A request to synthesize plain text into spoken audio.      Passed from the Voice, Synthesized audio returned by the TTS provider.      Streamed chunk-by-chunk bac, A speech recognition result produced by the STT provider.      Partial results a, SpeechRequest, SpeechResponse, TranscriptionResult, UUID (+12 more)

### Community 10 - "WebSocket Management"
Cohesion: 0.14
Nodes (16): get_websocket_manager(), Dependency provider for WebSocketManager with concrete voice pipeline dependenci, WebSocket, FastAPI WebSocket endpoint for real-time bi-directional audio streaming.      Ac, voice_stream(), Orchestrates the real-time voice intake workflow.      Coordinates the following, VoicePipeline, WebSocket (+8 more)

### Community 11 - "WebSocket Management"
Cohesion: 0.13
Nodes (11): Exception, Open the STT streaming connection.          Must be called once before ``send_au, Forward a raw audio frame to the STT provider.          Args:             chunk:, Process transcript events and yield synthesized audio chunks.          Iterates, Close the STT stream and release provider resources.          Idempotent: safe t, Invoke the dialogue engine with a final transcript and persist state.          R, Send assistant text to TTS and stream the resulting audio.          Args:, Raised when the pipeline encounters an unrecoverable coordination failure. (+3 more)

### Community 12 - "Data Extraction"
Cohesion: 0.22
Nodes (12): ConversationCompletedError, ExtractionError, IntakeAgentError, InvalidLLMResponseError, Raised when an LLM returns a response that cannot be parsed or lacks expected st, Base exception class for all clinical intake agent application errors., Raised when clinical validation or consistency checks fail., Raised when operations are attempted on a conversation session that has already (+4 more)

### Community 13 - "Summary Generation"
Cohesion: 0.20
Nodes (11): Conversation State, Dialogue Manager, Summary Generator, Validator, Voice Interface, ConversationState, DialogueState, MedicalState (+3 more)

### Community 14 - "Voice Pipeline"
Cohesion: 0.33
Nodes (8): main(), Stream audio frames in chunks to simulate real-time patient speech., stream_audio_file(), get_conversation_store(), get_dialogue_graph(), Dependency provider for the global ConversationStore instance.      Returns:, Dependency provider for the global DialogueGraph orchestration instance.      Th, uuid4

### Community 15 - "API Routes"
Cohesion: 0.25
Nodes (6): BaseHTTPMiddleware, Request, Response, Middleware for request ID generation, execution timing, request logging, and glo, Dispatches the HTTP request through tracing, timing, logging, and exception hand, RequestTracingAndExceptionMiddleware

### Community 16 - "Deepgram STT"
Cohesion: 0.29
Nodes (7): Deepgram STT, Sarvam TTS, Voice Pipeline, deepgram_stt, pipeline, protocols, sarvam_tts

### Community 17 - "Deepgram STT"
Cohesion: 0.33
Nodes (3): Close the Deepgram stream and release resources cleanly., Process incoming Error events from Deepgram., Process incoming Close events from Deepgram.

### Community 18 - "WebSocket Management"
Cohesion: 0.50
Nodes (4): Audio Session, WebSocket Manager, audio_session, websocket_manager

## Knowledge Gaps
- **40 isolated node(s):** `resampleBuffer`, `btnConnect`, `btnDisconnect`, `btnStart`, `btnStop` (+35 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **18 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `ConversationState` connect `Voice Pipeline` to `Data Extraction`, `Summary Generation`, `Summary Generation`, `Clinical Reasoning`, `Voice Pipeline`, `WebSocket Management`, `WebSocket Management`, `Voice Pipeline`?**
  _High betweenness centrality (0.073) - this node is a cross-community bridge._
- **Why does `DeepgramSTT` connect `Deepgram STT` to `Voice Pipeline`, `WebSocket Management`, `Voice Pipeline`, `Deepgram STT`?**
  _High betweenness centrality (0.053) - this node is a cross-community bridge._
- **Why does `AudioSession` connect `WebSocket Management` to `WebSocket Management`, `WebSocket Management`?**
  _High betweenness centrality (0.050) - this node is a cross-community bridge._
- **Are the 9 inferred relationships involving `VoicePipeline` (e.g. with `AudioChunk` and `SpeechRequest`) actually correct?**
  _`VoicePipeline` has 9 INFERRED edges - model-reasoned connections that need verification._
- **Are the 4 inferred relationships involving `DialogueGraph` (e.g. with `main()` and `ExtractionEngine`) actually correct?**
  _`DialogueGraph` has 4 INFERRED edges - model-reasoned connections that need verification._
- **What connects `resampleBuffer`, `btnConnect`, `btnDisconnect` to the rest of the system?**
  _224 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Voice Pipeline` be split into smaller, more focused modules?**
  _Cohesion score 0.07344632768361582 - nodes in this community are weakly interconnected._