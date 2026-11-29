# API contract — Attenda v4 · SQLite schema v5

All URLs below are relative to the FastAPI host, for example `http://127.0.0.1:8000`.

## Authentication

- Admin login: `POST /api/v1/auth/login` with `{ "username": "admin", "password": "..." }`.
- Dashboard requests use `Authorization: Bearer <access_token>`.
- Device requests use `X-Device-Token: <DEVICE_TOKEN from .env>`.
- `GET /api/v1/health` reports API and database schema status without authentication.

## New student registration — admin → backend

### 1. Load blank NFC cards into inventory

- `POST /api/v1/cards/inventory` — admin request:

```json
{ "card_uid": "AABBCCDD" }
```

- `GET /api/v1/cards/inventory` — lists cards with `available`, `reserved`, `assigned`, or `disabled` state.
- `DELETE /api/v1/cards/inventory/{card_uid}` — removes an `available` card; if registration history references it, the server marks it `disabled` instead of deleting historical data.

The UID must be read from the actual physical card before it is entered. The backend must not invent a UID. When creating a registration, the backend reserves the oldest `available` UID and returns it to the dashboard so staff can hand out the matching physical card.

### 2. Create a pending registration

- `POST /api/v1/registrations` — admin request:

```json
{
  "student_code": "23110001",
  "full_name": "Nguyen Van A",
  "class_name": "CE01"
}
```

Students can arrive in any order and enrollment is available before opening attendance. The response contains `registration_id`, the pre-reserved `card_uid`, and status `waiting_for_scan`. No row is inserted into `students` at this stage.

- `GET /api/v1/registrations` — returns registrations that are waiting for scan or captured and waiting for review.
- `GET /api/v1/registrations/{registration_id}/image` — admin-authenticated binary image response.
- `POST /api/v1/registrations/{registration_id}/retry` — clears the previous capture and returns a captured registration to `waiting_for_scan`.
- `POST /api/v1/registrations/{registration_id}/approve` — only a complete captured registration can be approved. This transaction creates the official `students`, `nfc_cards`, and `face_templates` rows and marks the inventory card `assigned`.
- `POST /api/v1/registrations/{registration_id}/reject` — rejects the pending registration, clears its biometric capture, and returns the reserved card to `available`.

### 3. Device uploads NFC + face capture

- `POST /api/v1/registrations/capture` — device-authenticated request:

```json
{
  "card_uid": "AABBCCDD",
  "face_embedding": "BASE64_EMBEDDING_BYTES",
  "embedding_dim": 512,
  "face_image_base64": "BASE64_JPEG_BYTES",
  "image_mime": "image/jpeg"
}
```

The server finds the pending registration by its reserved UID and stores the embedding plus decoded image bytes in `registration_queue`. `event_id` is optional for enrollment; if omitted, the server generates one. `model_name` and `model_version` are optional metadata; if omitted, the server stores `unspecified`. `embedding_dim` defaults to 512 and `image_mime` defaults to `image/jpeg`. Supported image MIME types are JPEG, PNG, and WebP; maximum decoded image size is 5 MB. Repeated upload with the same `event_id` and UID is idempotent. If no event ID is sent, a repeat upload for a card whose registration is already captured returns the existing captured registration without overwriting it. The browser loads the stored image from the authenticated image endpoint.

## Daily attendance — device → backend

Attendance is a separate process from new student registration. NFC alone never writes an attendance record.

### 1. Start verification after NFC read

- `POST /api/v1/verification/start` — device request:

```json
{ "event_id": "SCAN-0001", "card_uid": "AABBCCDD", "session_id": 1 }
```

`session_id` is optional. If omitted, the server associates the only active session when exactly one exists. For a valid active card with an active face template, the server returns `status: "pending"`, the student's ID, and the stored face embedding. Other statuses include `unregistered`, `inactive_card`, and `no_face_template`.

### 2. Complete verification after the camera comparison

- `POST /api/v1/verification/complete` — device request:

```json
{ "event_id": "SCAN-0001", "face_result": true }
```

The same `event_id` from the first request must be reused. The server records attendance only when the attempt is pending, has not expired, the card/student/template are still active, and `face_result` is true. A false result is stored as `face_mismatch`. Attempts expire after 90 seconds. Repeated completion requests do not create duplicate attendance.

The old direct `POST /api/v1/scans` endpoint is disabled with HTTP 410 so NFC-only requests cannot bypass face verification.

## Other admin endpoints

- `GET /api/v1/students`, `PUT /api/v1/students/{id}`, `DELETE /api/v1/students/{id}` — official student directory and deactivation. Direct `POST /api/v1/students` is disabled; new students must use the registration queue.
- `GET /api/v1/scans?limit=100` — daily verification attempts and legacy scan records, newest first.
- `GET /api/v1/stats` — counts in Vietnam local time.
- `GET /api/v1/faces`, `POST /api/v1/faces`, `DELETE /api/v1/faces/{id}` — face-template administration.
- `GET /api/v1/sessions`, `POST /api/v1/sessions` — attendance sessions.
- `GET /api/v1/attendance?session_id=1` — attendance records.
- `GET /api/v1/config` — server and database configuration.
- `WS /ws/events` — after connection, send `{"type":"auth","token":"<admin-token>"}`. Events include `scan.created`, `students.changed`, `registrations.changed`, `cards.changed`, `attendance.changed`, and `sessions.changed`.

## Common errors

- `401`: missing or invalid admin/device token.
- `404`: unknown registration, image, event, or student.
- `409`: duplicate UID/student code, card not available, invalid registration state, or conflicting event ID.
- `410`: an obsolete direct NFC-only write route is disabled.
- `422`: invalid payload, UID, Base64, image type, or image signature.

OpenAPI documentation: `http://127.0.0.1:8000/docs`.

### Attendance session requirements

- A session is eligible only when `is_active = true` and the current time is inside `starts_at <= now < ends_at`.
- The device may omit `session_id` only when exactly one eligible session exists. If there are no eligible sessions or more than one, the API returns HTTP 409; when multiple sessions overlap, send the intended `session_id`.
- Timestamp values with an explicit timezone are normalized to UTC. A timestamp without a timezone is interpreted as Asia/Ho_Chi_Minh local time.
- The first 10 minutes after `starts_at` count as `present`; successful verification after that grace period counts as `late`.
- The session is checked both when verification starts and when the face result completes. If it closes or ends in between, the attempt expires and no attendance row is written.


### ESP32 enrollment and attendance

A reserved UID sent to `POST /api/v1/verification/start` returns `registration_pending` or `registration_captured`. The device uses the reserved UID to enroll. Normal attendance start replies include a cosine threshold of 0.60 and a 512-dimensional float32 template for the configured model.

1. `POST /api/v1/registrations/capture/start` takes the event ID, reserved UID, Base64 embedding, dimension, model name/version, JPEG size and MIME type. It returns the next byte offset or the existing captured state.
2. `POST /api/v1/registrations/capture/chunk?event_id=...&offset=...` takes up to 4,096 raw JPEG bytes. The next offset acknowledges received data.
3. `POST /api/v1/registrations/capture/complete` takes the event ID and total image size. It completes a valid JPEG and makes the capture available for review. The dashboard supplies the reviewed capture ID when approving.

An unsuccessful `verification/complete` can send an optional `failure_reason` of `no_face`, `camera_error`, `link_error`, `model_error` or `ai_error` alongside `face_result: false`. Normal face mismatch uses only the boolean. `GET /api/v1/scans` includes the detailed reason when supplied. A pending attempt that never receives a result can expire. Details cannot be reconstructed for older attempts.

### Session management

- `GET /api/v1/sessions` returns the server-calculated state for each session.
- The dashboard supplies `exclusive=true` when creating or enabling a session to avoid overlapping windows for a reader without a selected session ID. Other clients can continue to address an explicit session.
- `PATCH /api/v1/sessions/{id}` takes `{"is_active":false}` to close or `{"is_active":true}` to re-enable within the scheduled window. Closing also expires unfinished attempts.
- `GET /api/v1/sessions/{id}/roster` returns the session and its students. New sessions snapshot the active directory on creation. Students who check in later are also included. Unmarked rows display as pending while scheduled or open and absent when closed or ended.
- `GET /api/v1/attendance?session_id=...` returns stored attendance records. Repeated successful scans preserve the first equivalent mark and its timestamp.
