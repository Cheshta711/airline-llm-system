# ✈ Airline LLM Booking System

A **production-style microservices architecture** for an AI-powered airline booking
platform. Users interact via natural language ("Book me the cheapest flight from
Mumbai to Bangalore tomorrow evening") and the system routes their intent through
an LLM pipeline to the correct backend services.

---

## Table of Contents

1. [Architecture Overview](#architecture-overview)
2. [Service Map](#service-map)
3. [Data Flow Diagram](#data-flow-diagram)
4. [Tech Stack](#tech-stack)
5. [Project Structure](#project-structure)
6. [Quick Start (Docker Compose)](#quick-start-docker-compose)
7. [Kubernetes Deployment](#kubernetes-deployment)
8. [AWS Deployment Guide](#aws-deployment-guide)
9. [Example API Calls](#example-api-calls)
10. [Sample End-to-End Flow](#sample-end-to-end-flow)
11. [Monitoring](#monitoring)
12. [Environment Variables](#environment-variables)
13. [Development Notes](#development-notes)

---

## Architecture Overview

```
                         ┌─────────────────────────────────────┐
                         │           CLIENT / BROWSER           │
                         └──────────────────┬──────────────────┘
                                            │ HTTP
                                            ▼
                         ┌─────────────────────────────────────┐
                         │         NGINX  (port 80)             │
                         │   Rate limiting · TLS termination    │
                         └──────────────────┬──────────────────┘
                                            │
                                            ▼
                  ┌─────────────────────────────────────────────────┐
                  │              API GATEWAY  :8000                  │
                  │  JWT auth · rate limit · request routing ·       │
                  │  Prometheus metrics · CORS                       │
                  └───┬──────────┬──────────┬──────────┬────────────┘
                      │          │          │          │
              ┌───────┘   ┌──────┘   ┌─────┘   ┌─────┘
              ▼           ▼          ▼          ▼
        ┌──────────┐ ┌──────────┐ ┌──────┐ ┌──────────┐
        │   LLM    │ │ Booking  │ │ Rec. │ │  User    │
        │ Service  │ │ Service  │ │ Svc  │ │ Service  │
        │  :8001   │ │  :8002   │ │:8003 │ │  :8005   │
        └────┬─────┘ └────┬─────┘ └──┬───┘ └──────────┘
             │            │          │
             │ HTTP        │ Kafka    │ Redis
             ▼            ▼          ▼
        ┌──────────┐  ┌──────────────────────────────────┐
        │ OpenAI   │  │  KAFKA  ──────► Notification Svc │
        │  API     │  │  topic:         :8004             │
        └──────────┘  │  bookings                        │
                      └──────────────────────────────────┘
                                    │
                      ┌─────────────┼──────────────┐
                      ▼             ▼               ▼
                  ┌───────┐    ┌───────┐      ┌───────┐
                  │ Mongo │    │ Redis │      │Grafana│
                  │  DB   │    │ Cache │      │:3000  │
                  └───────┘    └───────┘      └───────┘
```

---

## Service Map

| Service                | Port | Responsibility                                      |
|------------------------|------|-----------------------------------------------------|
| **NGINX**              | 80   | Reverse proxy, rate limiting, TLS                   |
| **API Gateway**        | 8000 | Auth, routing, rate limiting, metrics               |
| **LLM Service**        | 8001 | NL query parsing, intent detection, orchestration   |
| **Booking Service**    | 8002 | Flight search, booking CRUD, Kafka producer         |
| **Recommendation Svc** | 8003 | Personalised flight recommendations (Redis cached)  |
| **Notification Svc**   | 8004 | Kafka consumer, email/SMS dispatch, log             |
| **User Service**       | 8005 | Registration, login (JWT), profile management       |
| **MongoDB**            | 27017| Primary data store (users, bookings, flights, logs) |
| **Redis**              | 6379 | Cache, rate limiting, session data                  |
| **Kafka**              | 9092 | Async event bus (booking lifecycle events)          |
| **Prometheus**         | 9090 | Metrics scraping                                    |
| **Grafana**            | 3000 | Dashboards                                          |

---

## Data Flow Diagram

### Natural Language Query Flow

```
User: "Find cheapest flight from Mumbai to Bangalore tomorrow evening"

1. POST /query  →  API Gateway
       │  verify JWT, rate-limit check
       ▼
2. POST /llm/query  →  LLM Service
       │  LangChain chain:
       │    prompt_template + user_query
       │              ↓
       │         OpenAI GPT-4o-mini
       │              ↓
       │    ParsedIntent {
       │      intent:          SEARCH_FLIGHTS
       │      origin:          BOM
       │      destination:     BLR
       │      date:            2026-04-22
       │      time_preference: evening
       │      sort_by:         price
       │    }
       ▼
3. GET /flights/search?origin=BOM&destination=BLR&...  →  Booking Service
       │  Redis cache lookup  →  MISS
       │  MongoDB query with filters
       │  Sort by price ascending
       │  Cache result (5 min TTL)
       ▼
4. Response assembled by LLM Service:
   {
     "intent":  "SEARCH_FLIGHTS",
     "status":  "success",
     "message": "Found 6 flights. Cheapest: IndiGo at ₹3,249",
     "data":    { "flights": [...], "total": 6 }
   }
       ▼
5. API Gateway  →  Client
```

### Booking Creation + Event Flow

```
POST /bookings
       │
       ▼
Booking Service
  1. Validate flight + seat availability
  2. INSERT booking doc into MongoDB
  3. DECREMENT seats_available (atomic)
  4. PUBLISH  kafka topic=bookings  event_type=booking.created
       │
       ▼
Notification Service (Kafka consumer)
  1. Consume event
  2. Build email + SMS body with PNR
  3. send_email_notification()  →  [AWS SES in prod / log in dev]
  4. send_sms_notification()    →  [Twilio in prod / log in dev]
  5. INSERT notification log into MongoDB
```

---

## Tech Stack

| Layer              | Technology                             |
|--------------------|----------------------------------------|
| API Framework      | FastAPI + Uvicorn                      |
| LLM Orchestration  | LangChain + OpenAI GPT-4o-mini         |
| Primary Database   | MongoDB (Motor async driver)           |
| Cache / Rate Limit | Redis (redis-py asyncio)               |
| Message Queue      | Apache Kafka (aiokafka)                |
| Auth               | JWT (python-jose) + bcrypt             |
| Reverse Proxy      | NGINX                                  |
| Containerisation   | Docker + Docker Compose                |
| Orchestration      | Kubernetes (Deployments, HPA, Ingress) |
| Monitoring         | Prometheus + Grafana                   |

---

## Project Structure

```
airline-llm-system/
├── api-gateway/
│   ├── main.py            # FastAPI app, routing, middleware
│   ├── auth.py            # JWT creation & verification
│   ├── config.py          # Pydantic settings
│   ├── requirements.txt
│   └── Dockerfile
├── llm-service/
│   ├── main.py            # FastAPI app
│   ├── llm_engine.py      # LangChain chain, intent routing
│   ├── schemas.py
│   ├── config.py
│   ├── requirements.txt
│   └── Dockerfile
├── booking-service/
│   ├── main.py            # FastAPI app, flight search, booking CRUD
│   ├── database.py        # Motor MongoDB client
│   ├── kafka_producer.py  # Publishes booking events
│   ├── flight_seeder.py   # Seeds sample Indian airline data
│   ├── schemas.py
│   ├── config.py
│   ├── requirements.txt
│   └── Dockerfile
├── recommendation-service/
│   ├── main.py            # Personalised recommendations
│   ├── config.py
│   ├── requirements.txt
│   └── Dockerfile
├── notification-service/
│   ├── main.py            # FastAPI + Kafka consumer bootstrap
│   ├── kafka_consumer.py  # Async Kafka consumer loop
│   ├── notifier.py        # Email / SMS dispatchers
│   ├── database.py
│   ├── config.py
│   ├── requirements.txt
│   └── Dockerfile
├── user-service/
│   ├── main.py            # Registration, login, profile CRUD
│   ├── auth.py            # bcrypt + JWT
│   ├── database.py
│   ├── schemas.py
│   ├── config.py
│   ├── requirements.txt
│   └── Dockerfile
├── shared/
│   ├── models/            # Pydantic domain models (Flight, Booking, User, Events)
│   └── utils/             # Redis client, logger, ID generator
├── k8s/
│   └── base/
│       ├── namespace.yaml
│       ├── deployments.yaml
│       ├── services.yaml
│       └── ingress.yaml
├── nginx/
│   └── nginx.conf
├── monitoring/
│   ├── prometheus.yml
│   └── grafana/provisioning/
│       ├── datasources/prometheus.yml
│       └── dashboards/airline_dashboard.json
├── docker-compose.yml
└── README.md
```

---

## Quick Start (Docker Compose)

### Prerequisites

- Docker ≥ 24 and Docker Compose v2
- An OpenAI API key

### 1. Clone and configure

```bash
git clone https://github.com/your-org/airline-llm-system.git
cd airline-llm-system

cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

**.env.example**
```env
OPENAI_API_KEY=sk-your-real-key-here
JWT_SECRET_KEY=change-me-to-a-random-32-char-string
```

### 2. Build and start all services

```bash
docker compose up --build -d
```

Wait ~30 seconds for Kafka and MongoDB to become healthy, then check:

```bash
docker compose ps
```

All services should show `healthy` or `running`.

### 3. Verify health

```bash
curl http://localhost:8000/health
# {"status":"ok","service":"api-gateway"}

curl http://localhost:8002/health
# {"status":"ok","service":"booking-service"}
```

### 4. Stop everything

```bash
docker compose down -v    # -v also removes volumes (wipes data)
```

---

## Kubernetes Deployment

### Local (minikube / kind)

```bash
# Build images locally
docker build -t airline-api-gateway:latest        -f api-gateway/Dockerfile .
docker build -t airline-llm-service:latest         -f llm-service/Dockerfile .
docker build -t airline-booking-service:latest     -f booking-service/Dockerfile .
docker build -t airline-recommendation-service:latest -f recommendation-service/Dockerfile .
docker build -t airline-notification-service:latest -f notification-service/Dockerfile .
docker build -t airline-user-service:latest        -f user-service/Dockerfile .

# If using minikube, load images into it:
minikube image load airline-api-gateway:latest
# ... repeat for each image

# Apply manifests
kubectl apply -f k8s/base/namespace.yaml
kubectl apply -f k8s/base/
```

### AWS EKS Deployment

```bash
# 1. Create EKS cluster
eksctl create cluster \
  --name airline-llm \
  --region ap-south-1 \
  --nodegroup-name standard \
  --node-type t3.medium \
  --nodes 3

# 2. Push images to ECR
AWS_ACCOUNT=123456789012
REGION=ap-south-1
ECR=$AWS_ACCOUNT.dkr.ecr.$REGION.amazonaws.com

aws ecr get-login-password --region $REGION | \
  docker login --username AWS --password-stdin $ECR

for svc in api-gateway llm-service booking-service \
           recommendation-service notification-service user-service; do
  docker tag airline-$svc:latest $ECR/airline-$svc:latest
  docker push $ECR/airline-$svc:latest
done

# 3. Update image references in k8s/base/deployments.yaml to use ECR URLs
# 4. Install AWS Load Balancer Controller (for Ingress)
# 5. Apply manifests
kubectl apply -f k8s/base/
```

---

## Example API Calls

### Register a user

```bash
curl -X POST http://localhost:8000/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "name":     "Rahul Sharma",
    "email":    "rahul@example.com",
    "password": "secret123",
    "phone":    "+919876543210"
  }'
```

### Login and get JWT

```bash
TOKEN=$(curl -s -X POST http://localhost:8000/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"rahul@example.com","password":"secret123"}' \
  | jq -r .access_token)

echo $TOKEN
```

### Natural language query — find flights

```bash
curl -X POST http://localhost:8000/query \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "Find me the cheapest flight from Mumbai to Bangalore tomorrow evening"}'
```

**Response:**
```json
{
  "intent":  "SEARCH_FLIGHTS",
  "status":  "success",
  "message": "Found 5 flights from BOM to BLR. Cheapest: IndiGo at ₹3,249.",
  "parsed": {
    "intent":          "SEARCH_FLIGHTS",
    "origin":          "BOM",
    "destination":     "BLR",
    "date":            "2026-04-22",
    "time_preference": "evening",
    "sort_by":         "price",
    "passengers":      1,
    "confidence":      0.97
  },
  "data": {
    "flights": [
      {
        "flight_id":        "FL3A9C12B7F0",
        "airline":          "IndiGo",
        "flight_number":    "6E452",
        "origin":           "BOM",
        "destination":      "BLR",
        "departure_time":   "2026-04-22T18:30:00",
        "arrival_time":     "2026-04-22T20:15:00",
        "duration_minutes": 105,
        "price":            3249.00,
        "seats_available":  42,
        "stops":            0
      }
    ],
    "total": 5
  }
}
```

### Natural language query — book a flight

```bash
curl -X POST http://localhost:8000/query \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"query": "Book flight FL3A9C12B7F0 for 1 passenger"}'
```

### Direct flight search (REST)

```bash
curl "http://localhost:8000/flights/search?origin=BOM&destination=DEL&date=2026-04-22&sort_by=price"
```

### Get personalised recommendations

```bash
curl http://localhost:8000/recommendations \
  -H "Authorization: Bearer $TOKEN"
```

### Cancel a booking

```bash
curl -X DELETE http://localhost:8000/bookings/BK1A2B3C4D5E \
  -H "Authorization: Bearer $TOKEN"
```

---

## Sample End-to-End Flow

**User types:** `"Find cheapest flight tomorrow evening from Mumbai to Bangalore"`

```
Step 1  CLIENT
        POST /query  {"query": "Find cheapest flight tomorrow evening..."}
        Header: Authorization: Bearer <JWT>

Step 2  API GATEWAY  :8000
        ├─ Verify JWT → OK, user_id=USR001
        ├─ Rate limit check (Redis key rate_limit:192.168.1.1) → OK (3/60)
        └─ Forward POST /llm/query → LLM Service :8001

Step 3  LLM SERVICE  :8001
        ├─ Build prompt with today's date injected
        ├─ POST https://api.openai.com/v1/chat/completions
        │     model: gpt-4o-mini, temperature: 0
        │     → ParsedIntent {
        │         intent:          SEARCH_FLIGHTS
        │         origin:          BOM
        │         destination:     BLR
        │         date:            2026-04-22        ← "tomorrow" resolved
        │         time_preference: evening
        │         sort_by:         price             ← "cheapest" detected
        │         passengers:      1
        │         confidence:      0.97
        │       }
        └─ Route → _search_flights()

Step 4  BOOKING SERVICE  :8002
        ├─ cache_get("flights:BOM:BLR:2026-04-22:price:evening") → MISS
        ├─ MongoDB query:
        │     db.flights.find({
        │       origin: "BOM", destination: "BLR",
        │       departure_date: "2026-04-22",
        │       departure_hour: {$gte:17, $lt:21},
        │       seats_available: {$gte:1}
        │     }).sort("price", 1).limit(20)
        │     → 5 flights found
        ├─ cache_set("flights:BOM:BLR:...", result, ttl=300)
        └─ Return FlightSearchResponse {flights:[...], total:5}

Step 5  LLM SERVICE
        └─ Build human-readable message + assemble QueryResponse

Step 6  API GATEWAY  →  CLIENT
        200 OK  {intent, status, message, parsed, data}

─────────────────────────────────────────────────────────────────────────────

User then books the cheapest flight:

Step 7  CLIENT
        POST /bookings  {"flight_id":"FL...", "passengers":1}

Step 8  BOOKING SERVICE
        ├─ Validate flight + seats
        ├─ Generate booking_id=BK..., pnr=HX7K2A
        ├─ INSERT bookings document (MongoDB)
        ├─ UPDATE flights.seats_available -= 1
        └─ PRODUCE Kafka message:
             topic: bookings
             event: {
               event_type: "booking.created",
               payload: {booking_id, user_id, pnr, total_price, flight_info}
             }

Step 9  NOTIFICATION SERVICE  (Kafka consumer)
        ├─ Consume message from topic=bookings
        ├─ Build email: "✈ Booking Confirmed – PNR HX7K2A …"
        ├─ send_email_notification() → [logs in dev / SES in prod]
        ├─ send_sms_notification()   → [logs in dev / Twilio in prod]
        └─ INSERT notification log (MongoDB)

Step 10  CLIENT receives:
         {
           "booking_id": "BK1A2B3C4D5E",
           "pnr":        "HX7K2A",
           "status":     "confirmed",
           "total_price": 3249.00
         }
```

---

## Monitoring

### Prometheus — http://localhost:9090

Key metrics exposed by each service:

| Metric                                | Service      | Description                    |
|---------------------------------------|--------------|--------------------------------|
| `gateway_requests_total`              | API Gateway  | Total requests by method+path  |
| `gateway_request_latency_seconds`     | API Gateway  | Request latency histogram      |
| `llm_queries_total`                   | LLM Service  | Queries by intent              |
| `llm_query_latency_seconds`           | LLM Service  | LLM call latency               |
| `bookings_created_total`              | Booking Svc  | Total bookings made            |
| `bookings_cancelled_total`            | Booking Svc  | Total cancellations            |
| `flight_search_latency_seconds`       | Booking Svc  | Search latency histogram       |
| `recommendations_served_total`        | Rec. Service | Total recommendation responses |
| `notifications_sent_total`            | Notif. Svc   | By channel + event type        |
| `users_registered_total`              | User Service | Total registrations            |
| `user_logins_total`                   | User Service | By result (success/failure)    |

### Grafana — http://localhost:3000 (admin / admin)

Pre-provisioned dashboard **"Airline LLM System"** shows:
- Request rate and p95 latency (API Gateway)
- LLM query breakdown by intent
- Booking creation rate
- Flight search latency
- Notification delivery count

---

## Environment Variables

| Variable                     | Default                            | Service(s)         |
|------------------------------|------------------------------------|--------------------|
| `OPENAI_API_KEY`             | `sk-placeholder`                   | llm-service        |
| `JWT_SECRET_KEY`             | `super-secret-change-in-production`| gateway, user-svc  |
| `MONGO_URL`                  | `mongodb://mongo:27017`            | booking, user, notif|
| `MONGO_DB_NAME`              | `airline_booking`                  | booking, user, notif|
| `REDIS_URL`                  | `redis://redis:6379`               | all services       |
| `KAFKA_BOOTSTRAP_SERVERS`    | `kafka:9092`                       | booking, notif     |
| `BOOKING_SERVICE_URL`        | `http://booking-service:8002`      | gateway, llm, rec  |
| `LLM_SERVICE_URL`            | `http://llm-service:8001`          | gateway            |
| `RECOMMENDATION_SERVICE_URL` | `http://recommendation-service:8003`| gateway, llm      |
| `USER_SERVICE_URL`           | `http://user-service:8005`         | gateway            |
| `EMAIL_ENABLED`              | `false`                            | notification-svc   |
| `SMS_ENABLED`                | `false`                            | notification-svc   |

---

## Development Notes

### Running a single service locally

```bash
# From project root
cd booking-service
MONGO_URL=mongodb://localhost:27017 \
REDIS_URL=redis://localhost:6379 \
KAFKA_BOOTSTRAP_SERVERS=localhost:9092 \
uvicorn main:app --reload --port 8002
```

### Adding a new intent

1. Add the intent name to `ParsedIntent.intent` field description in `llm_engine.py`
2. Add a branch in `LLMEngine._route()`
3. Implement the handler method `_my_new_intent()`
4. Update the SYSTEM_PROMPT rules if needed

### MongoDB schema reference

**flights** collection:
```json
{
  "flight_id":        "FL3A9C12B7F0",
  "airline":          "IndiGo",
  "flight_number":    "6E452",
  "origin":           "BOM",
  "destination":      "BLR",
  "departure_time":   "2026-04-22T18:30:00",
  "arrival_time":     "2026-04-22T20:15:00",
  "departure_hour":   18,
  "departure_date":   "2026-04-22",
  "duration_minutes": 105,
  "price":            3249.00,
  "seats_available":  42,
  "stops":            0,
  "aircraft_type":    "A320"
}
```

**bookings** collection:
```json
{
  "booking_id":  "BK1A2B3C4D5E",
  "user_id":     "USR001",
  "flight_id":   "FL3A9C12B7F0",
  "passengers":  1,
  "total_price": 3249.00,
  "status":      "confirmed",
  "pnr":         "HX7K2A",
  "flight_info": { "airline": "IndiGo", "origin": "BOM", ... }
}
```

**users** collection:
```json
{
  "user_id":           "USR001",
  "name":              "Rahul Sharma",
  "email":             "rahul@example.com",
  "phone":             "+919876543210",
  "hashed_password":   "$2b$12$...",
  "role":              "user",
  "preferred_airlines": ["IndiGo", "Air India"],
  "frequent_flyer_id": null
}
```

**notifications** collection:
```json
{
  "notification_id": "uuid",
  "user_id":         "USR001",
  "event_type":      "booking.created",
  "subject":         "✈ Booking Confirmed – PNR HX7K2A",
  "channels":        ["email", "sms"],
  "sent_at":         "2026-04-21T10:30:00"
}
```

### Redis key patterns

| Key Pattern                         | TTL    | Contents                     |
|-------------------------------------|--------|------------------------------|
| `flights:{orig}:{dest}:{date}:...`  | 5 min  | Flight search results (JSON) |
| `recommendations:{user_id}`         | 10 min | Personalised rec list (JSON) |
| `user:{user_id}`                    | 5 min  | User profile (JSON)          |
| `rate_limit:{client_ip}`            | 60 sec | Request counter (int)        |

---

## License

MIT — use freely, deploy responsibly.
