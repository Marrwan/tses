# TSES Authentication Service

An authentication service allowing users to request OTPs, verify them to receive JWTs, and view audit logs. Built with Django, DRF, Redis, and Celery.

## Requirements

- Docker
- Docker Compose

## Quick Start

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Marrwan/tses.git
   cd tses
   ```

2. **Configure Environment:**
   Copy `.env.example` to `.env`. The defaults are set up for Docker.
   ```bash
   cp .env.example .env
   ```

3. **Start the Application:**
   Run the following command to build and start all services (Django, Postgres, Redis, Celery).
   ```bash
   docker compose up --build
   ```

   *Note: This might take a few minutes on the first run as images are downloaded and built.*

4. **Access the Application:**
   The API is available at `http://localhost:8000`.

## API Documentation

Interactive Swagger UI documentation is available at:
- **Swagger UI:** [http://localhost:8000/api/docs/](http://localhost:8000/api/docs/)
- **Schema:** [http://localhost:8000/api/schema/](http://localhost:8000/api/schema/)

## Testing the Flow (Demo Guide)

### 1. OTP Request
**Endpoint:** `POST /api/v1/auth/otp/request`
- **Body:** `{"email": "user@example.com"}`
- **Success:** Returns 202 Accepted. Check Docker logs for the "email sent" message with the OTP.
- **Rate Limit:** Try sending >3 requests within 10 minutes to see 429 Too Many Requests.

### 2. OTP Verify
**Endpoint:** `POST /api/v1/auth/otp/verify`
- **Body:** `{"email": "user@example.com", "otp": "<OTP_FROM_LOGS>"}`
- **Success:** Returns 200 OK with `access` and `refresh` JWT tokens.
- **Failures:**
  - Wrong OTP: Returns 400 Bad Request.
  - 5 Failed Attempts: Returns 423 Locked with retry ETA.

### 3. Audit Logs
**Endpoint:** `GET /api/v1/audit/logs`
- **Auth:** Requires `Bearer <ACCESS_TOKEN>` header.
- **Params:** `email`, `event` (e.g. `OTP_REQUESTED`, `OTP_VERIFIED`), `from_date`, `to_date`.
- **Response:** Paginated list of audit logs.

## Project Structure

- `accounts`: Handles OTP generation, verification, and user management.
- `audit`: Handles audit log recording and retrieval.
- `core`: Project settings and configuration.
- `services`: Shared utilities.

## Technologies

- **Django & DRF**: Web framework and API.
- **Redis**: Caching, Rate limiting (Atomic), and Celery Broker.
- **Celery**: Asynchronous background tasks (Email, Logging).
- **PostgreSQL**: Primary database.
- **Drf-Spectacular**: OpenAPI schema generation.
