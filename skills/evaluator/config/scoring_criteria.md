# Scoring Criteria for Article Evaluation

This file defines the criteria used to score articles. The state manager loads this and can update it dynamically based on user feedback.

## Resonance Scoring (60% weight)

Score how well the article aligns with current interests and focus areas:

### High Resonance (80-100)
- Directly addresses current projects or problems
- Offers actionable insights for ongoing work
- Covers topics in the user's active learning queue
- Provides solutions to recent challenges

### Medium Resonance (50-79)
- Related to general interests but not immediately actionable
- Provides useful background knowledge
- Covers adjacent domains with potential cross-pollination

### Low Resonance (0-49)
- Tangential to current interests
- Only superficially relevant
- No clear connection to ongoing work or learning

## Novelty Scoring (40% weight)

Score how new, unique, or surprising the information is:

### High Novelty (80-100)
- Introduces completely new concepts or frameworks
- Challenges existing assumptions with strong evidence
- Presents novel combinations or applications
- Breaks important news or announcements

### Medium Novelty (50-79)
- Provides new perspectives on familiar topics
- Offers incremental improvements or updates
- Summarizes recent developments comprehensively

### Low Novelty (0-49)
- Rehashes well-known information
- Provides only surface-level coverage
- Duplicate of content already processed

## Current Focus Areas

(Managed by state manager - these evolve over time)

- Agentic AI and autonomous systems
- Claude API and Anthropic ecosystem
- Developer tooling and productivity
- Novel ML architectures and techniques

## Exclusion Criteria

Articles should receive lower scores if they are:

- Pure marketing content without technical substance
- Clickbait with disappointing content
- Duplicates of recent articles
- Non-technical content without engineering relevance
