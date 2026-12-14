# Maya: voice sales agent for real estate

Maya picks up calls for Nestora Homes, a made-up builder with projects in Gurgaon and Delhi. You can ask her things like "do you have a 3 BHK in Gurgaon with a gym under 2 crore?" and she searches the flats table and answers out loud. She only talks about flats that actually came back from the database. If she can't help, she passes the caller to the sales team, or notes the question down so someone can answer it later.

**Live demo:** https://maya-voice-sales-agent.onrender.com

- Sales dashboard: [/](https://maya-voice-sales-agent.onrender.com/)
- Talk to Maya from the dashboard: [/live](https://maya-voice-sales-agent.onrender.com/live)
- Customer call page (works on phones): [/call](https://maya-voice-sales-agent.onrender.com/call)
- Try it by typing instead of talking: [/testing](https://maya-voice-sales-agent.onrender.com/testing)

It runs on Render's free plan, so if nobody has used it for a while the first load can take about a minute while it wakes up.

All the projects, flats, people and calls in here are fake demo data.

## What you need

- A Deepgram API key for speech to text (Nova-3) and the voice (Aura). New accounts get free credit.
- A Groq API key for the LLM. The free tier is enough. I use `openai/gpt-oss-120b`, with `gpt-oss-20b` and `qwen3.8-27b` as backups.
- Docker, Python 3.10 or newer, and Node 18 or newer.

Everything else is free and runs on your machine. Embeddings come from `all-MiniLM-L6-v2` through fastembed, so there is no embeddings API to pay for. Calls happen in the browser, so there is no Twilio bill either.

## Running it

```bash
# keys
cp .env.example .env        # put your DEEPGRAM_API_KEY and GROQ_API_KEY in here

# database (Postgres 16 with pgvector, on port 5433)
docker compose up -d

# backend
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python seed.py    # 10 projects, about 226 flats, plus some demo calls and leads
.venv/bin/uvicorn app.main:app --reload --port 8000

# frontend, in a second terminal
cd frontend
npm install
npm run dev                 # then open http://localhost:5173
```

The quickest way to try it is the Call testing page. You type instead of talking, and it only needs the Groq key. After that, open Live call, press Connect a call and talk. Wear headphones, otherwise Maya can hear herself through the speakers.

To run the tests: `cd backend && .venv/bin/python -m pytest -q`. They use the seeded database but don't need any API keys.

## Calls without a phone number

A real phone number costs money every minute, so I skipped it. Maya takes calls in the browser instead. The mic audio goes to the server over a WebSocket, a bit like a WhatsApp web call.

The Live call page is for the team. Customers get a separate page at `/call` that you can share as a link or a QR code, and it works on phones.

Phones only give a website the microphone over https. A Cloudflare quick tunnel gives you a free https link without signing up:

```bash
cloudflared tunnel --url http://localhost:5173
# share https://<the-name-it-prints>.trycloudflare.com/call
```

The link stays up while your laptop is on. If you want it running all the time, deploy it somewhere free like Render with a Neon Postgres database (Neon has pgvector). Run `npm run build` first and the backend will serve the frontend too.

## What happens during a call

```mermaid
flowchart LR
  Mic[Browser mic] -- webm/opus chunks --> WS[FastAPI WebSocket]
  WS -- stream --> STT[Deepgram Nova-3]
  STT -- end of turn --> Agent[Groq LLM agent]
  Agent -- tool call --> Search[(Postgres + pgvector)]
  Search -- matching flats --> Agent
  Agent -- sentences --> TTS[Deepgram Aura]
  TTS -- mp3 --> WS --> Speaker[Browser speaker]
  Agent -. leads, handoffs, gaps .-> DB[(Postgres)]
```

1. The browser sends a chunk of mic audio every 250 ms and the backend passes it straight on to Deepgram, which sends back words while the person is still talking.
2. When Deepgram hears a pause, that sentence goes to the agent.
3. The model picks a tool. `search_inventory` runs SQL filters (BHK, city, area, budget, facing, amenities) and then sorts what's left by vector similarity. The other tools are `get_projects`, `save_lead`, `handoff_to_human` and `log_knowledge_gap`.
4. The reply streams back and every finished sentence goes to Deepgram's voice right away, so Maya starts talking before the full answer is written.
5. If the caller talks over her, she stops and the rest of that reply is dropped.
6. When the call ends I save the transcript, a one line summary, the outcome and the average response time for the dashboard.

## Where things are

```
backend/app/
  call_ws.py      the live call: speech in, agent, speech out, interruptions, timing
  agent.py        prompt, tools and the tool loop (voice and Call testing share it)
  llm.py          Groq client: streaming, tool calls, switching models
  search.py       SQL filters plus pgvector ranking
  speech.py       Deepgram settings, sentence splitting, cleaning text for speech
  embeddings.py   local MiniLM embeddings
  routers/        dashboard API and the text test chat
  schema.sql      tables, created on startup
backend/seed.py   fake Gurgaon and Delhi inventory and demo history
frontend/src/
  pages/          Overview, Human queue, Knowledge gaps, Leads, Call log, Reports,
                  Live call, Call testing, Settings, and the customer /call page
  hooks/useCall.ts  mic, WebSocket and the audio playback queue
```
