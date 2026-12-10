# The project explained

A guide to every file, how the parts work together, and how to answer questions
about it. Read sections 1 to 3 first; they are enough for a two-minute explanation.

## 1. What the project does

A service desk analyst gets a new IT ticket. Today they search old tickets by hand
to see if the problem was solved before. This assistant does that work in about 11
seconds. For one new ticket it gives:

1. **Labels:** category, subcategory, priority and assignment group, each with a confidence.
2. **Similar past tickets:** the five closest ones.
3. **A recommended fix:** root cause and steps, taken from those past tickets.
4. **Evidence:** which ticket each suggestion came from, with an exact quote.
5. **An honest fallback:** if the ticket is vague it asks a question; if there is no
   good evidence it hands the ticket to a human instead of guessing.

It only analyses and recommends. It never changes or closes a ticket. The analyst
decides, and can mark the result useful, incorrect or unresolved.

## 2. The idea in one paragraph

This is retrieval-augmented generation (RAG). The LLM is not asked "how do I fix
this?" from its own memory, because it would invent answers and could not show
proof. Instead we first **retrieve** past tickets that match, then let the LLM
**write** the answer using only those tickets, then **check in code** that every
quote it gives really exists in the ticket it cites. The LLM does the reading and
writing; plain rules decide whether an answer is allowed at all.

## 3. The flow for one ticket

`src/pipeline.py` runs these steps in order:

| Step | File | What happens | Uses the LLM |
| --- | --- | --- | --- |
| 1. Mask | `masking.py` | Emails, phone numbers and employee IDs are replaced with `[EMAIL]`, `[PHONE]`, `[EMP_ID]` | no |
| 2. Search | `search.py` | Finds the 20 most similar past tickets | no (embedding API only) |
| 3. Classify | `classifier.py` | Picks the four labels, using the five nearest tickets | yes |
| 4. Rerank | `reranker.py` | Scores the 20 candidates 0 to 10 and keeps the best five | yes |
| 5. Gate | `gate.py` | Rules decide: answer, several paths, ask, or hand off | no |
| 6. Recommend | `recommender.py` | Writes cause and steps with quotes; code checks the quotes | yes |
| 7. Save | `store.py` | Writes the audit record to SQLite | no |

Then the screen shows the result and the analyst gives feedback, which is saved too.

## 4. The data

`data/tickets_all.csv` holds 1,000 synthetic tickets.

| Column | Meaning |
| --- | --- |
| `ticket_id` | INC00001 to INC01000 |
| `title`, `description` | What the user wrote |
| `category`, `subcategory`, `priority`, `assignment_group` | The correct labels |
| `application`, `environment`, `status`, `created_at`, `resolved_at` | Used for filters and MTTR |
| `root_cause`, `resolution` | How it was fixed (empty for open tickets) |
| `issue_group` | Which tickets are the same problem. **Hidden from the assistant; used only to score it** |
| `is_restricted` | Sensitive ticket. Never indexed, searched or shown |

Facts worth remembering: 5 categories, 15 subcategories, 4 priorities, 6 assignment
groups; 850 resolved and 150 open; 200 issue groups of five tickets each; 100
restricted tickets (20 whole groups), leaving **900 searchable**.

## 5. Each file

### `src/data.py`: load the data

- `load_tickets()` reads the CSV into a list of dicts.
- `indexable(tickets)` drops the restricted ones. This is the single place where
  sensitive tickets are removed, so nothing later can show them.
- `taxonomy(tickets)` returns the allowed values for every label and filter. The
  classifier uses it so the LLM cannot invent a label.

### `src/masking.py`: hide personal data

- `mask(text)` uses three regular expressions to replace emails, phone numbers and
  employee IDs.
- The patterns are written so ticket IDs (INC00072) and dates are left alone.
- It runs before anything is sent to OpenAI: the query, the stored tickets, and
  every prompt. A test recorded all text sent for five tickets with personal data
  and found none in it.

### `src/embeddings.py`: text to numbers

- An embedding turns a text into a list of 1,536 numbers, so that texts with the
  same meaning get similar numbers even with different words ("VPN drops" and
  "cannot stay connected remotely").
- `embed(texts)` calls OpenAI `text-embedding-3-small` and makes each vector length 1.
- `embed_tickets(texts)` saves the 900 ticket vectors to `data/ticket_vectors.npy`,
  so the app does not pay for them again on every start.

### `src/search.py`: hybrid search

Two rankings are made for the new ticket:

- **BM25 (keywords).** Scores tickets by shared words, giving more weight to rare
  words. Good at exact things like error codes and product names.
- **Embeddings (meaning).** Dot product between the query vector and every ticket
  vector. Good when the wording differs.

They are combined with **reciprocal rank fusion**:

```
score = 1 / (60 + keyword_rank) + 2 / (60 + embedding_rank)
```

Ranks are used rather than raw scores because the two methods score on different
scales. The 2 means embeddings count twice as much, because they measured better on
this data. The top 20 by this score are returned.

Also in this file:

- **Filters (FR-07):** application, category, subcategory, status, assignment group,
  environment and a date range. Tickets that fail a filter are removed before ranking.
- Everything is held in memory with NumPy. With 900 tickets a vector database would
  add setup and nothing else.
- `issue_group` is stripped from every result.

### `src/llm.py`: one way to call the LLM

- `ask_json(prompt)` sends the prompt to `gpt-4o-mini` at temperature 0 in JSON mode
  and returns a Python dict.
- If the reply is not valid JSON it tries once more, then raises a clear error.
- Every LLM step uses this one function, so the model is changed in one place.

### `src/classifier.py`: the labels (FR-01)

- The prompt holds the allowed labels, the five nearest past tickets with their
  correct labels, and the new ticket.
- **The LLM picks, the neighbours check.** If the LLM returns a label that is not in
  the allowed list, it is replaced by the most common label among the neighbours.
- **Confidence is counted, not guessed.** It is the share of the five neighbours
  that have the same label. Four of five agree means 0.8. We do not ask the LLM how
  sure it is, because that number is unreliable.
- If the LLM call fails, the neighbours' most common labels are used.

### `src/reranker.py`: a careful second look

- Search is fast but shallow: it can rank a ticket high because it shares a product
  name. The reranker lets the LLM actually read the 20 candidates.
- One LLM call returns, for each candidate, a **score from 0 to 10** (same problem or
  not) and a short **cause label** such as "mailbox near quota".
- The best five are kept. The cause labels tell the gate whether the candidates agree.
- Measured effect: the top result is a true duplicate 80% of the time after search
  and 97% after reranking.

### `src/gate.py`: the evidence gate (FR-05)

No LLM here, only four rules in order, so every decision can be explained:

| Rule | Outcome |
| --- | --- |
| The ticket has fewer than two specific words | `needs_clarification` |
| No resolved candidate scores 7 or more | `needs_human_review` |
| The strong candidates all have the same cause label | `answered` |
| The strong candidates have different cause labels | `multiple_paths` |

- "Specific words" means words left after removing about 50 generic ones (system,
  help, issue, not, working).
- Only **resolved** tickets count as evidence, because open tickets have no fix.
- The threshold 7 came from measurement: look-alike tickets scored 6 or less and
  true duplicates mostly 8 or more.

### `src/recommender.py`: the fix, with proof (FR-03, FR-04)

- The LLM sees only the strong matches and is told to use nothing else.
- It returns one path per root cause: `root_cause`, `steps`, and `evidence`. Each
  evidence item has a `ticket_id`, a `quote` and a `reason`.
- **The check, in code:** the ticket must be one of the strong matches, and the quote
  must appear word for word in that ticket's root cause or resolution. Evidence that
  fails is dropped. A path with no evidence left is dropped.
- Confidence is the average rerank score of the cited tickets, divided by 10.
- For `needs_clarification` it returns a fixed question; for `needs_human_review` it
  returns nothing. Neither costs an LLM call.

### `src/pipeline.py`: everything in order

- `analyze(ticket)` calls the seven steps and returns one result dict:
  `ticket`, `classification`, `similar`, `outcome`, `recommendation`, `timestamps`
  and `analysis_id`.
- If the recommender ends up with no checked evidence, the outcome becomes
  `needs_human_review`.
- The screen and the evaluation both call this one function.

### `src/store.py`: audit, feedback and MTTR (FR-06, FR-08, FR-09)

A SQLite file, `data/assistant.db`, with four tables:

| Table | Holds |
| --- | --- |
| `analyses` | The full result of every analysis |
| `evidence` | One row per candidate: ranks, scores, whether it was cited, the quote |
| `feedback` | The analyst's verdict: useful, incorrect or unresolved, with a comment |
| `ticket_timing` | When the ticket was created, recommended and decided |

- `save_analysis(result)` and `get_analysis(id)` write and read the audit record.
- `save_feedback(id, target, verdict, comment)` stores feedback on the
  recommendation or on one similar ticket.
- `mttr_report()` compares the manual baseline (created to resolved, from the CSV)
  with the assisted time, per priority.

### Other files

| File | Purpose |
| --- | --- |
| `scripts/eval_retrieval.py` | Scores the search on all 900 tickets; no LLM cost |
| `scripts/eval_full.py` | Scores the whole assistant on 90 tickets |
| `tests/` | 48 pytest tests for the LLM helper, masking, classifier and storage |
| `src/api/main.py` | A FastAPI health endpoint |
| `ui/app.py` | The Streamlit screen |
| `docs/evaluation_report.md` | The measured results |

## 6. The numbers

| Measure | Result |
| --- | --- |
| True duplicate in the top 5 (search) | 96.2% |
| True duplicate in the top 20 (search) | 99.7% |
| Top result is a true duplicate, after reranking | 97% |
| Category / subcategory / assignment group / priority accuracy | 98% / 95% / 92% / 82% |
| Recommendations that cite a true duplicate | 56 of 57 (98%) |
| Vague tickets that got a clarifying question | 10 of 10 |
| No-evidence tickets correctly handed to a human | 11 of 20 |
| Time per ticket | 11 seconds on average |
| Manual baseline, all priorities | 37.8 hours |

**How it is scored.** Each test ticket is removed from the search and sent in as if
new (leave-one-out). The assistant is right if it finds tickets from the same hidden
`issue_group`.

## 7. Requirements and where they are met

| Requirement | Where |
| --- | --- |
| FR-01 Classification with confidence | `classifier.py` |
| FR-02 Duplicate and similarity detection | `search.py`, `reranker.py` |
| FR-03 Resolution recommendation | `recommender.py` |
| FR-04 Evidence: source ticket, excerpt, reason | `recommender.py` (checked quotes) |
| FR-05 Confidence and fallback | `gate.py` |
| FR-06 Analyst feedback | `store.py` (`save_feedback`), screen buttons |
| FR-07 Search and filtering | `search.py` (`passes_filters`) |
| FR-08 Audit-friendly output | `store.py` (`analyses`, `evidence` tables) |
| FR-09 MTTR against a manual baseline | `store.py` (`mttr_report`) |
| Sensitive data | `data.py` (`indexable`), `masking.py` |

## 8. Questions you may be asked

**Why RAG instead of just asking the LLM?**
The LLM alone would answer from general knowledge, could invent steps, and could not
show where the answer came from. With retrieval, every suggestion points to a real
past ticket in this organisation, and we can check the quote.

**How do you stop the LLM making things up?**
Three ways. It only sees tickets that passed the gate. Its quotes are checked word
for word in code. And if nothing passes the check, no recommendation is shown.

**Why both keywords and embeddings?**
Keywords catch exact terms like "error 809". Embeddings catch the same problem in
different words. Honest note: on this data embeddings alone scored slightly higher
in the top 5 (97.9% against 96.2%); at 20 results they are equal, and the reranker
reads all 20.

**Why is the gate rules and not an LLM?**
A decision to answer or escalate must be explainable and repeatable. Four rules can
be read by anyone; an LLM's decision cannot.

**How is confidence calculated?**
For labels: the share of the five nearest tickets with the same label. For the
recommendation: the average rerank score of the cited tickets. Neither is the LLM's
own opinion of itself.

**Why no vector database?**
900 vectors fit in memory and a search takes milliseconds. A vector database would
be the right choice at hundreds of thousands of tickets.

**How do you protect sensitive data?**
Restricted tickets are removed when the data is loaded, so they are never indexed or
shown. Personal data is masked before any text goes to OpenAI and before it is
stored or displayed.

**What is the biggest weakness?**
When the real past ticket is not available (we tested with the restricted ones), a
similar-looking ticket about the same application can pass the gate. This happened
for 9 of 20 such tickets. The analyst still sees the evidence and decides, and can
mark it incorrect.

**How do you measure MTTR?**
The manual baseline is created-to-resolved time from history: 37.8 hours on average.
The assistant answers in about 11 seconds, which removes the searching and diagnosis
part. The data has no separate diagnosis time, so the saving is an estimate; the
system records the timestamps needed to measure it on live tickets.

**What would you do with more time?**
Use stored feedback to lower the score of tickets that misled before, test on real
tickets, tune the threshold on a separate set of data, and mask more kinds of
personal data such as names.

## 9. How to run it

```powershell
pip install -r requirements.txt
python -m src.pipeline            # three sample tickets, end to end
python -m scripts.eval_retrieval  # search scores
python -m scripts.eval_full       # full evaluation, about 5 minutes
python -m pytest tests            # 48 tests
```

Every file in `src/` can also be run alone, for example `python -m src.gate`.
