## Purpose

The conversation engine conducts a structured yet natural medical interview that gathers clinically relevant information while minimizing unnecessary questions.

Rather than following a fixed questionnaire, the agent dynamically determines the next question based on the information already collected during the conversation.

---

## Conversation Principles

The agent should:

* Speak naturally.
* Ask one question at a time.
* Never overwhelm the patient.
* Avoid repeating answered questions.
* Confirm ambiguous information.
* Adapt to the patient's responses.
* Prioritize the chief complaint before collecting background information.
* Never diagnose or suggest treatments.

---

## Natural Language Understanding

The agent must understand:

✓ Descriptions
✓ Symptoms
✓ Body locations
✓ Time references
✓ Modifiers
✓ Negative responses

---

## Information Collection Strategy

This is where the intelligence lives.

Example

Patient: "I've had fever since yesterday."

The agent should automatically infer:

Chief Complaint: ✓ Fever
Duration: ✓ Yesterday

It should NOT ask

What is your chief complaint?

because that information already exists.

This section explains inference rules.

---

## Dynamic Questioning

Rule 1
Never ask for information already known.

Rule 2
Prioritize questions that clarify the current complaint.

Rule 3
Delay background questions until the current illness is understood.

Rule 4
Ask only one follow-up question.

Rule 5
If multiple fields are missing,
choose the highest-priority field.

Example

Patient: I have chest pain.

Don't ask
Age?
Allergies?
Smoking?

Ask: "Where exactly is the pain?"

---

## Question Prioritization Matrix

| Priority | Information          |
|----------|----------------------|
| 1        | Chief complaint      |
| 2        | Duration             |
| 3        | Severity             |
| 4        | Associated symptoms  |
| 5        | Red flag symptoms    |
| 6        | Past medical history |
| 7        | Medications          |
| 8        | Allergies            |
| 9        | Lifestyle            |
| 10       | Family history       |

This prioritizes: what matters now → what background information is needed

---

## Conversation Lifecycle

Greeting
↓
Consent
↓
Chief Complaint
↓
History of Present Illness
↓
Associated Symptoms
↓
Past Medical History
↓
Current Medications
↓
Allergies
↓
Lifestyle
↓
Review
↓
Summary
↓
End Session

---

## Conversation State Transitions

State

Greeting
↓
Chief Complaint
↓
Symptom Clarification
↓
Medical History
↓
Medication Review
↓
Summary Review
↓
Completed

Each state has
entry conditions
exit conditions

---

## Session Completion

Review collected information
↓
Ask
"Is there anything else you'd like the doctor to know?"
↓
Generate summary
↓
End

---

## Handling Special Situations

Examples

1. Patient changes topic
"I also have diabetes."
↓
Store it.
Continue the original question afterwards.
2. Patient interrupts
Resume from previous question.
3. Patient corrects themselves
"No, actually it's been 5 days."
↓
Replace previous duration.
4. Patient says
"I don't know."
↓
Mark field as unknown.
Continue.
5. Silence
Repeat once.
Then rephrase.
6. Mixed language
Continue in patient's preferred language.

---

## Example Conversations

Example

Agent
Hello, I'm here to collect some information before you meet the doctor.
↓
Patient
I've had stomach pain for two days.
↓
Agent
Where exactly is the pain?
↓
Patient
Lower right side.
↓
Agent
On a scale of 1 to 10, how severe is it?
↓
...
↓
Summary