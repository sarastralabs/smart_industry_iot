# Smart Industry IoT — Next.js Frontend

Real-time safety monitoring dashboard built with Next.js 16, React 19, TypeScript, and Tailwind CSS.

## Features

- **Real-time WebSocket connection** to FastAPI backend
- **Live sensor data charts** (gas, temperature, humidity)
- **Risk assessment gauge** with LSTM-powered scoring
- **Violation detection feed** with live updates
- **Alert log** with severity indicators
- **Simulation controls** for testing without hardware
- **Responsive design** optimized for monitoring screens

## Quick Start

### Development

```bash
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000)

### Production Build

```bash
npm run build
npm start
```

## Tech Stack

- **Next.js 16** (App Router)
- **React 19**
- **TypeScript**
- **Tailwind CSS 4**
- **Recharts** (sensor history visualization)
- **Lucide React** (icons)
- **WebSocket** (real-time updates)

## Project Structure

```
frontend/
├── app/
│   ├── layout.tsx       # Root layout
│   ├── page.tsx         # Main dashboard page
│   └── globals.css      # Global styles
├── components/
│   ├── Header.tsx       # Top nav with status pills
│   ├── KpiStrip.tsx     # KPI cards (risk, gas, temp, etc.)
│   ├── RiskGauge.tsx    # Canvas-based risk gauge
│   ├── SensorChart.tsx  # Line chart for sensor history
│   ├── ViolationFeed.tsx # Live detection feed
│   ├── AlertLog.tsx     # Alert history
│   └── SimulationPanel.tsx # Testing controls
├── lib/
│   ├── types.ts         # TypeScript interfaces
│   ├── constants.ts     # Configuration constants
│   ├── api.ts           # REST API client
│   └── hooks/
│       └── useWebSocket.ts # WebSocket hook
└── package.json
```

## Configuration

Edit `lib/constants.ts` to change backend URLs:

```typescript
export const API_BASE = "http://localhost:8000";
export const WS_URL   = "ws://localhost:8000/ws";
```

## Backend Integration

The frontend expects these FastAPI endpoints:

**REST:**
- `GET  /sensors/latest`
- `GET  /sensors/recent?limit=30`
- `GET  /detections/recent?limit=20`
- `GET  /alerts?limit=20`
- `GET  /risk/latest`
- `POST /sensors` (inject sensor reading)
- `POST /detections` (inject detection)
- `POST /admin/clear` (clear history)

**WebSocket:**
- `ws://localhost:8000/ws`
  - `snapshot` — initial state on connect
  - `sensor` — new sensor reading
  - `detection` — new violation
  - `alert` — risk alert triggered
  - `risk` — updated risk score

## Deployment

### Vercel / Netlify

```bash
npm run build
# Deploy the .next folder
```

### Docker

```dockerfile
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm ci
COPY . .
RUN npm run build

FROM node:20-alpine
WORKDIR /app
COPY --from=builder /app/.next ./.next
COPY --from=builder /app/public ./public
COPY --from=builder /app/package*.json ./
RUN npm ci --only=production
EXPOSE 3000
CMD ["npm", "start"]
```

## License

MIT
