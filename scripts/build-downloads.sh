#!/usr/bin/env bash
# Baut downloads/leadfactory-ai-kit.zip aus den KI-Leitfäden im Repository.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
k="$tmp/LeadFactory-AI-Kit"; mkdir -p "$k/Claude-Skill"
(cd ai/claude-skill && zip -qr -X "$k/Claude-Skill/leadfactory.zip" leadfactory)
cp ai/chatgpt-anleitung.md "$k/ChatGPT-Anleitung.md"
cp CLAUDE.md AGENTS.md README.md LICENSE docs/TROUBLESHOOTING.md docs/email/marketing-eligibility.md "$k/"
cp backend/.env.local.example "$k/backend.env.local.example"
(cd "$tmp" && zip -qr -X leadfactory-ai-kit.zip LeadFactory-AI-Kit)
mkdir -p downloads && cp "$tmp/leadfactory-ai-kit.zip" downloads/
echo "✓ downloads/leadfactory-ai-kit.zip"
