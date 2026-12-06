# VentureOS — Project Brief

## Project Purpose

VentureOS is an AI venture-underwriting project.

The immediate goal is **not** to build a marketplace, fundraising platform, co-founder network, or full SaaS business.

For V1, the objective is simple:

> Build an accurate, evidence-based Venture Qualification Engine that can analyse an early-stage company and ultimately produce a high-quality VC-style investment memo.

This is initially a learning/building project. If the qualification engine becomes genuinely useful, it may later be tested with founders and potentially developed into a business.

---

# Core V1 Workflow

The intended long-term V1 pipeline is:

**Venture Intake**

↓

**Metrics & Valuation Calculator**

↓

**Evidence Framework**

↓

**Founder Signal Engine**

↓

**Market Attractiveness Engine**

↓

**Company / Idea / USP Engine**

↓

**Traction / Evidence Engine**

↓

**Investment Engine**

↓

**AI Due Diligence / Gap Detection**

↓

**Full Investment Memo**

Build these sequentially. Do not prematurely implement later features.

---

# Core Design Principles

## 1. Evidence before opinion

VentureOS must not simply generate confident AI commentary.

Important conclusions should distinguish between:

- verified facts
- founder-provided claims
- external evidence
- VentureOS inference
- unknown information

Where appropriate, assessments should also contain a confidence level.

The system should be transparent about what it knows and what it does not know.

---

## 2. Deterministic calculations before LLM reasoning

If a metric can be calculated mathematically, VentureOS should calculate it directly rather than asking an LLM to calculate or estimate it.

An early **Metrics & Valuation Calculator** should therefore support approximately 20 common startup/VC calculations:

1. MRR
2. ARR
3. Month-on-month growth
4. Year-on-year / ARR growth
5. CAGR
6. Gross margin
7. Burn rate
8. Cash runway
9. CAC
10. LTV
11. LTV:CAC
12. CAC payback period
13. Customer/logo churn
14. Gross Revenue Retention
15. Net Revenue Retention
16. Burn multiple
17. Rule of 40
18. Pre-money valuation
19. Post-money valuation
20. Investor ownership / dilution

Later, company-type-specific metrics can be added.

Examples:

- GMV
- take rate
- ARPU
- contribution margin
- DAU/MAU
- cohort retention
- SAFE dilution
- revenue multiples

Calculators should only run when the necessary inputs exist and when the metric is relevant.

---

## 3. Stage awareness

VentureOS must recognise that:

- pre-seed
- seed
- Series A
- later-stage

companies should not be assessed using identical expectations.

For example, lack of revenue may be normal at pre-seed but highly material at a later stage.

---

## 4. Research critically

Do not blindly accept founder claims.

If a founder says:

> “We have no competitors.”

VentureOS should independently investigate competitors and alternatives.

If a founder claims a very large TAM, VentureOS should attempt to determine the actual relevant market.

The system should distinguish:

**Founder claim**

from

**VentureOS independent assessment**

---

# Main Intelligence Modules

## Founder Signal Engine

Eventually assess areas such as:

- founder-market fit
- domain expertise
- technical capability
- commercial capability
- previous startup experience
- leadership
- evidence of execution
- team complementarity
- missing capabilities

The initial priority should be extracting evidence accurately before introducing complicated scoring.

---

## Market Attractiveness Engine

Assess:

- market definition
- market size
- growth
- customer pain
- structural tailwinds
- competitive intensity
- fragmentation
- regulation
- market maturity
- investor activity
- exit environment
- why now
- bull case
- bear case
- key risks

Avoid generic market commentary.

Research should be specific to the company's actual target market.

---

## Company / USP Engine

Assess:

- problem
- solution
- target customer
- product
- business model
- direct competitors
- indirect competitors
- existing alternatives
- USP
- differentiation
- defensibility
- proprietary technology/data
- distribution advantages
- switching costs
- scalability
- pricing power

The engine should actively challenge whether the claimed USP is genuinely differentiated.

---

## Traction / Evidence Engine

Depending on company stage and business model, analyse:

- revenue
- ARR/MRR
- growth
- customers
- users
- retention
- churn
- partnerships
- pilots
- product usage
- hiring
- previous funding
- customer concentration
- unit economics

Use deterministic calculations whenever possible.

---

## Investment Engine

Combine the previous modules into an investment assessment.

Important outputs should include:

- investment thesis
- main reasons to invest
- main reasons not to invest
- major risks
- key assumptions
- critical unknowns
- timing / why now
- bull case
- bear case

Avoid reducing the entire investment decision to a single opaque score.

---

## AI Due Diligence

The system should identify missing information that could materially change the investment decision.

Example:

**Known:** 12 enterprise customers.

**Unknown:** Customer concentration.

**Risk:** Revenue dependence on a small number of clients.

**Question:** What percentage of ARR comes from the top three customers?

Eventually founder answers should be able to update the analysis.

---

# Final V1 Output — Investment Memo

VentureOS should ultimately generate a complete VC-style investment memo containing approximately:

1. Executive Summary
2. Company Overview
3. Investment Thesis
4. Founders / Team
5. Market
6. Product
7. USP / Defensibility
8. Competition
9. Traction
10. Business Model / Economics
11. Key Risks
12. Bull Case
13. Bear Case
14. Outstanding Due Diligence
15. Investment Assessment

The final memo should be based on structured analysis generated by the earlier engines rather than one giant prompt asking an LLM to research and write everything at once.

---

# Technical Approach

We will build this incrementally with Claude Code.

Priorities:

- simple architecture
- understandable code
- modular components
- clear data models
- strong validation
- reliable calculations
- structured outputs
- tests for important functionality
- documented reasoning

Avoid overengineering.

Do not build unnecessary infrastructure before it is required.

Do not introduce databases, authentication, complex UI, marketplace functionality, investor matching, co-founder matching, or payment infrastructure unless explicitly requested later.

---

# Development Philosophy

Work one meaningful feature at a time.

For each feature:

1. Understand the requirement.
2. Propose the simplest appropriate architecture.
3. Explain important design decisions.
4. Implement the feature.
5. Test normal inputs.
6. Test edge cases and bad inputs.
7. Fix errors.
8. Update documentation.
9. Keep the code understandable.

The goal is not just for Claude to build VentureOS.

The goal is for me to understand what is being built and progressively improve my knowledge of AI systems, software architecture, venture analysis, and autonomous research workflows.

When uncertain, prefer simplicity, transparency, and evidence over complexity or impressive-looking output.

Treat this document as the high-level source of truth for VentureOS V1 unless later instructions explicitly change the scope.