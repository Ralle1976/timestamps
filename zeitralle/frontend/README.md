# TimeStamps Frontend

Modern React-based frontend for the TimeStamps time tracking system.

## Tech Stack

- **React 18** - UI library
- **TypeScript** - Type safety
- **Vite** - Build tool and dev server
- **React Router v6** - Client-side routing
- **Zustand** - State management
- **Tailwind CSS** - Styling
- **Supabase** - Authentication and database
- **Axios** - HTTP client
- **date-fns** - Date utilities
- **React Hook Form** - Form handling
- **React Hot Toast** - Notifications
- **Lucide React** - Icons

## Project Structure

```
src/
├── components/          # Reusable UI components
│   ├── auth/           # Authentication components
│   ├── common/         # Common UI components (Button, Card, etc.)
│   ├── team/           # Team management components
│   └── time/           # Time tracking components
├── hooks/              # Custom React hooks
│   ├── useAuth.ts
│   ├── useTimeEntry.ts
│   └── useTeam.ts
├── layouts/            # Layout components
│   ├── Header.tsx
│   ├── Navigation.tsx
│   └── MainLayout.tsx
├── pages/              # Page components
│   ├── LoginPage.tsx
│   ├── DashboardPage.tsx
│   ├── TimeTrackingPage.tsx
│   └── TeamsPage.tsx
├── services/           # API and external services
│   ├── api.ts          # Axios client with interceptors
│   ├── supabase.ts     # Supabase client
│   ├── timeEntryService.ts
│   └── teamService.ts
├── store/              # Zustand state management
│   ├── authStore.ts
│   ├── timeEntryStore.ts
│   └── teamStore.ts
├── types/              # TypeScript type definitions
│   ├── database.ts     # Database models
│   └── api.ts          # API request/response types
├── utils/              # Utility functions
│   ├── cn.ts           # Class name merger
│   └── dateFormat.ts   # Date formatting utilities
├── App.tsx             # Main app component with routing
├── main.tsx            # Entry point
└── index.css           # Global styles
```

## Getting Started

### Prerequisites

- Node.js >= 18.0.0
- npm >= 9.0.0

### Installation

```bash
# Install dependencies
npm install

# Copy environment variables
cp .env.example .env

# Edit .env with your Supabase credentials
# VITE_SUPABASE_URL=https://your-project.supabase.co
# VITE_SUPABASE_ANON_KEY=your-anon-key
# VITE_API_BASE_URL=http://localhost:8000
```

### Development

```bash
# Start development server
npm run dev

# Type checking
npm run type-check

# Lint code
npm run lint

# Run tests
npm run test
```

### Build

```bash
# Build for production
npm run build

# Preview production build
npm run preview
```

## Key Features

### 1. Authentication
- Login with email/password via Supabase
- Protected routes with role-based access
- Automatic session management
- Persistent login state

### 2. Time Tracking
- **ClockInButton**: Large, prominent button for clock in/out
- **TimeEntryList**: Display today's time entries
- **WorkDurationDisplay**: Show daily/weekly/monthly statistics
- Automatic time rounding based on tenant settings
- Support for breaks and manual corrections

### 3. Team Management
- **TeamSelector**: Dropdown for selecting teams
- **TeamList**: Display all active teams
- Assign users to teams
- Team-based time tracking

### 4. State Management
- Zustand for global state
- Separate stores for auth, time entries, and teams
- Persistent auth state in localStorage
- Automatic data refresh on actions

### 5. API Integration
- Axios client with interceptors
- Automatic JWT token injection
- Error handling and retry logic
- Type-safe API calls

## Components

### Common Components

**Button** - Reusable button with variants
```tsx
<Button variant="primary" size="lg" onClick={handleClick}>
  Click me
</Button>
```

**Card** - Container component
```tsx
<Card variant="elevated">
  <CardHeader>
    <CardTitle>Title</CardTitle>
  </CardHeader>
  <CardContent>Content here</CardContent>
</Card>
```

**Spinner** - Loading indicator
```tsx
<Spinner size="md" />
```

### Time Components

**ClockInButton** - Main time tracking button
```tsx
<ClockInButton kolonneId={selectedTeamId} />
```

**TimeEntryList** - Display time entries
```tsx
<TimeEntryList />
```

**WorkDurationDisplay** - Show statistics
```tsx
<WorkDurationDisplay />
```

### Team Components

**TeamSelector** - Team dropdown
```tsx
<TeamSelector value={teamId} onChange={setTeamId} />
```

**TeamList** - Display teams
```tsx
<TeamList />
```

## Custom Hooks

### useAuth
```tsx
const { user, isAuthenticated, login, logout, isAdmin } = useAuth();
```

### useTimeEntry
```tsx
const {
  todayEntries,
  workDuration,
  currentStatus,
  clockIn,
  refresh
} = useTimeEntry();
```

### useTeam
```tsx
const { activeTeams, selectedTeam, selectTeam } = useTeam();
```

## Environment Variables

```env
# Supabase
VITE_SUPABASE_URL=https://your-project.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key-here

# API
VITE_API_BASE_URL=http://localhost:8000
```

## Styling

- **Tailwind CSS** for utility-first styling
- **Custom animations** for smooth transitions
- **Responsive design** for mobile and desktop
- **Dark mode support** (planned for Phase 2)

## Testing

```bash
# Run unit tests
npm run test

# Run tests in watch mode
npm run test:watch

# Run tests with UI
npm run test:ui
```

## Deployment

### Vercel (Recommended)

```bash
# Install Vercel CLI
npm install -g vercel

# Deploy
vercel
```

### Environment Variables on Vercel
Set these in your Vercel project settings:
- `VITE_SUPABASE_URL`
- `VITE_SUPABASE_ANON_KEY`
- `VITE_API_BASE_URL`

## Next Steps (Phase 2)

- [ ] PWA offline support
- [ ] Dark mode
- [ ] Advanced filtering for time entries
- [ ] CSV/PDF export UI
- [ ] Reporting dashboard
- [ ] User profile management
- [ ] Settings page
- [ ] Notification preferences
- [ ] Multi-language support

## Contributing

1. Create a feature branch
2. Make your changes
3. Run tests and linting
4. Submit a pull request

## License

Proprietary - TimeStamps Project
