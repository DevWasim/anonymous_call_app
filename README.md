# Anonymous Real-Time Communication Platform

A production-ready anonymous real-time communication platform for video, audio, and text chat with random matching.

## Features

- **Anonymous Communication**: No accounts, no login required
- **Multiple Modes**: Video chat, audio chat, and text chat
- **Random Matching**: Connect with strangers instantly
- **Privacy First**: No chat logs, no media storage, peer-to-peer connections
- **Admin Panel**: Secure admin dashboard for moderation
- **Scalable Architecture**: Redis for real-time state, MySQL for persistent data

## Tech Stack

### Backend
- Django 5.0 with Django Channels (ASGI)
- Redis for channel layers and caching
- MySQL for persistent admin data
- Daphne ASGI server

### Frontend
- React 18 with Vite
- WebRTC for peer-to-peer media
- WebSocket for signaling
- Modern CSS design system

### Infrastructure
- Docker & Docker Compose
- Nginx reverse proxy
- SSL/HTTPS ready

## Quick Start

### Prerequisites
- Docker and Docker Compose
- Node.js 18+ (for local development)
- Python 3.11+ (for local development)

### Development Setup

1. **Clone the repository**
   ```bash
   cd anonyms-video-app
   ```

2. **Backend Setup**
   ```bash
   cd backend
   cp .env.example .env
   # Edit .env with your configuration
   
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   pip install -r requirements.txt
   
   # Run migrations
   python manage.py migrate
   
   # Create admin user
   python manage.py createsuperuser
   
   # Start development server
   python manage.py runserver
   ```

3. **Frontend Setup**
   ```bash
   cd frontend
   cp .env.example .env
   
   npm install
   npm run dev
   ```

4. **Start Redis** (required for channels)
   ```bash
   docker run -d -p 6379:6379 redis:7-alpine
   ```

### Production Deployment

1. **Configure environment**
   ```bash
   cp .env.example .env
   # Edit .env with production values
   ```

2. **Deploy with Docker Compose**
   ```bash
   docker-compose up -d
   ```

3. **Run database migrations**
   ```bash
   docker-compose exec backend python manage.py migrate
   ```

4. **Create admin user**
   ```bash
   docker-compose exec backend python manage.py createsuperuser
   ```

## Architecture

```
┌─────────────┐       ┌─────────────┐
│   Browser   │←WebRTC→│   Browser   │
│  (React)    │       │  (React)    │
└──────┬──────┘       └──────┬──────┘
       │ WebSocket           │ WebSocket
       ▼                     ▼
┌──────────────────────────────────────┐
│          Nginx Reverse Proxy         │
└──────────────────┬───────────────────┘
                   │
        ┌──────────┴──────────┐
        ▼                     ▼
┌───────────────┐    ┌───────────────┐
│   Django      │    │   React       │
│   Channels    │    │   Frontend    │
│   (ASGI)      │    │   (Static)    │
└───────┬───────┘    └───────────────┘
        │
    ┌───┴───┐
    ▼       ▼
┌───────┐ ┌───────┐
│ Redis │ │ MySQL │
└───────┘ └───────┘
```

## Project Structure

```
anonyms-video-app/
├── backend/
│   ├── apps/
│   │   ├── core/           # Core utilities, middleware
│   │   ├── matchmaking/    # User matching logic
│   │   ├── signaling/      # WebRTC signaling
│   │   ├── chat/           # Text chat
│   │   └── admin_panel/    # Admin API and models
│   ├── config/
│   │   ├── settings/       # Django settings
│   │   ├── asgi.py         # ASGI entry point
│   │   └── urls.py         # URL routing
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── components/     # Reusable components
│   │   ├── pages/          # Page components
│   │   ├── hooks/          # Custom React hooks
│   │   ├── services/       # API and WebSocket services
│   │   ├── context/        # React context providers
│   │   └── utils/          # Helper functions
│   ├── package.json
│   └── Dockerfile
├── nginx/
│   ├── nginx.conf
│   └── Dockerfile
├── docker-compose.yml
└── README.md
```

## Admin Panel

Access the admin panel at `/secure-admin-panel/login` (configurable).

Features:
- Live dashboard with real-time statistics
- Reports management
- Ban/unban users by IP or fingerprint
- Session analytics
- Force disconnect capability

## Security

- All WebSocket connections authenticated
- Rate limiting on connections and messages
- IP-based and fingerprint-based banning
- No storage of chat messages or media
- HTTPS-first design
- Security headers via Nginx

## WebRTC Configuration

For production, configure your own TURN server:

```env
TURN_SERVER=turn:your-turn-server.com:3478
TURN_USERNAME=your-username
TURN_PASSWORD=your-password
```

Recommended TURN servers:
- Coturn (self-hosted)
- Twilio
- Xirsys

## License

MIT License
