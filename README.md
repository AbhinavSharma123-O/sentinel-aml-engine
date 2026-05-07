# Sentinel OS — Intelligent AML Engine

Sentinel OS is an enterprise-grade Anti-Money Laundering (AML) and Compliance platform. It combines real-time transaction monitoring, graph-based topological analysis, and generative AI to detect and investigate complex financial crimes.

## Core Architecture
* **Backend:** FastAPI (Python) for high-concurrency async event processing.
* **Frontend:** React (Vite) with ForceGraph2D for interactive network visualization.
* **Velocity Engine:** Redis cache for sub-millisecond transaction aggregation.
* **Topology Engine:** Neo4j Graph Database for multi-hop entity resolution and circular flow detection.
* **AI Layer:** Gemini 2.5 Flash for automated FinCEN SAR (Suspicious Activity Report) drafting.

## Features
* **Real-Time Triage Queue:** Processes 100+ TPS with live risk scoring.
* **Entity 360 Resolution:** Quantexa-style deep dive into corporate structures, bridging nodes, and shared PII identifiers.
* **Compliance GRC:** Maps typologies (Structuring, Layering, Fan-In) directly to federal statutes (BSA § 5324, 18 U.S.C. § 1956).
* **Sanctions Screening:** Live OFAC SDN list matching and internal analyst watchlists.
* **Evidence Packaging:** One-click generation of JSON/TXT investigation bundles.

## Running Locally
This project is fully containerized. 
1. Add your Gemini API key to a `.env` file.
2. Run `docker-compose up --build -d`
3. Access the dashboard at `http://localhost:5173`