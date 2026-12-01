# College Helpdesk RAG

An independent, local retrieval-augmented generation
application for evaluating external RAG interoperability.

## Architecture

- FastAPI REST API
- TF-IDF document retrieval
- Ollama local language model
- JSON-based knowledge base
- Evidence identifiers and citations

## Integration

The application exposes a question-answering endpoint
for external evaluation platforms.

It does not access benchmark reference answers,
evaluation labels, or evaluation results.

## Data Disclaimer

All college policies in this repository are synthetic
and intended only for technical demonstration.

## Evaluation Scope

The initial knowledge base is a controlled integration
fixture. Results obtained from it do not establish
general-purpose RAG performance or production readiness.