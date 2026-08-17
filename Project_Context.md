# NAPIC Agentic AI PoC

## Research Project
Agentic AI for Autonomous Data Analytics Report Consolidation.

## Case Study
NAPIC Malaysian House Price Index (MHPI) quarterly reporting.

## Objective
Develop and evaluate an Agentic AI PoC capable of:
1. acquiring MHPI source data,
2. analysing and consolidating quarterly analytics,
3. generating a draft report following the existing NAPIC MHPI reporting structure,
4. supporting conversational analytics,
5. validating generated statements against source evidence,
6. allowing human review before approval.

## Architecture

NAPIC Website
↓
Local Versioned Repository
↓
n8n Ingestion / Data Preparation / Tools
↓
Structured analytics_summary
↓
Dify Agentic AI Workflow
↓
LLM + RAG + Tools
↓
Planning Agent
↓
Analytics Agent
↓
Narrative Agent
↓
Consolidation Agent
↓
Validation Agent
↓
Draft MHPI Report
↓
Human Validation

## Source Strategy
Hybrid.

Primary source:
NAPIC official website.

Every fetched source file must also be stored locally with:
- source URL
- download timestamp
- reporting quarter
- filename
- version/reference

The local version is used for reproducibility and evaluation.

## AI Design

LLM:
Local model through Ollama.

Preferred candidate:
Qwen3:8B.

Baseline:
Llama 3.2:3B.

RAG is used for:
- historical MHPI quarterly reports,
- report structure,
- reporting terminology,
- approved writing examples,
- analytics catalogue.

RAG must NOT be treated as the authoritative source for current-quarter numeric values.

Current-quarter numerical evidence must come from structured source data.

## Agentic AI Capabilities

The PoC should demonstrate:
- reasoning
- planning
- tool use
- analytics interpretation
- retrieval
- orchestration
- narrative generation
- reflection
- self-correction
- validation
- human-in-the-loop review

## Output

The generated draft should follow the existing NAPIC MHPI quarterly report structure:

1. Overview
2. All House Price Index by State
3. House Price Index by Type
4. Terraced House Price Index
5. High-Rise Unit Price Index
6. Semi-Detached House Price Index
7. Detached House Price Index

The goal is analytical and narrative equivalence, not pixel-perfect reproduction of the PDF.

## Evaluation

Evaluate:
- time efficiency
- completeness
- accuracy
- consistency
- traceability
- human validation outcome