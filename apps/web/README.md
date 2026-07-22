# CogniCall Web Application

Next.js frontend for the CogniCall AI Voice Workforce Platform.

## Tech Stack

- **Next.js 15** — App Router, Server Components
- **TypeScript** — Type-safe development
- **Tailwind CSS** — Utility-first styling
- **Shadcn UI** — Accessible component library
- **Zustand** — Client-side state management

## Structure

```
src/
├── app/                    # Next.js App Router pages
│   ├── (auth)/             # Authentication pages
│   └── (dashboard)/        # Protected dashboard pages
├── components/
│   ├── ui/                 # Shadcn UI components
│   ├── layout/             # Layout components (sidebar, header)
│   └── features/           # Feature-specific components
├── hooks/                  # Custom React hooks
├── lib/                    # Utilities, API client, constants
├── store/                  # Zustand stores
└── types/                  # TypeScript type definitions
```

## Setup

```bash
npm install
cp ../../.env.example ../../.env
npm run dev
```

Open http://localhost:3000

## Environment Variables

```
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_WS_URL=ws://localhost:8000
```
