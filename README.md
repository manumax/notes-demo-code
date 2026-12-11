# Notes API

This repository contains the baseline FastAPI implementation described by the Product Knowledge Base in [`notes-demo-docs`](https://github.com/manumax/notes-demo-docs).

The API stores notes in memory. A note has a `priority` of `low`, `medium`, or `high` that defaults to `medium`, an integer `id`, a non-empty `title`, non-empty `content`, an optional list of `tags`, and a boolean `pinned` flag that defaults to `false`. `priority` and `pinned` are always present in responses and are independent of each other. The `priority` value is trimmed of surrounding whitespace and then matched exactly and case-sensitively against `low`, `medium`, and `high`; a non-null value that is not one of those three after trimming, including an empty or whitespace-only string and a non-string value such as `3`, returns HTTP `422 Unprocessable Entity` with FastAPI's default validation error body. An omitted or `null` `priority` uses the default `medium`. Each tag is a non-empty string; tags are matched exactly, including case and whitespace, and duplicate values on a note are stored once. `tags` is always present in responses and is empty when the note has none. Data is lost when the process stops.

## Run locally

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload
```

The server listens on `http://127.0.0.1:8000`. FastAPI's interactive documentation is available at [`/docs`](http://127.0.0.1:8000/docs).

## Example

Create a note:

```bash
curl -X POST http://127.0.0.1:8000/notes \
  -H 'content-type: application/json' \
  -d '{"priority":"high","title":"Shopping list","content":"Milk and coffee","tags":["personal","shopping"],"pinned":true}'
```

List notes:

```bash
curl http://127.0.0.1:8000/notes
```

Notes are returned with pinned notes first, then the remaining notes in ascending `id` order within each group. `priority` does not affect the order.

List only notes that carry an exact tag:

```bash
curl 'http://127.0.0.1:8000/notes?tag=shopping'
```

Search titles with `q`:

```bash
curl 'http://127.0.0.1:8000/notes?q=milk'
```

`q` matches any note whose `title` contains it as a literal substring, ignoring case for the ASCII letters `A`–`Z` only: `q=MILK` matches titles containing `milk`, `Milk`, or `MILK`, while `q=cafe` does not match a title containing `Café`. Surrounding whitespace is trimmed from `q`, and an absent, empty, or whitespace-only `q` applies no title filter. Only `title` is searched; `content` and `tags` are never matched.

Filter by priority with `prio`:

```bash
curl 'http://127.0.0.1:8000/notes?prio=high'
```

The query parameter is `prio`; it matches the note's `priority` exactly after trimming surrounding whitespace. An invalid value returns HTTP `422` with FastAPI's default validation error body, and a valid value that matches no note returns HTTP `200` with an empty array. A `prio` supplied without a value is treated as absent, while an empty or whitespace-only value returns HTTP `422`.

Sending `q` and `tag` returns only notes that satisfy both. The same applies to any combination of `q`, `tag`, and `prio`: only notes that satisfy every supplied filter are returned.

```bash
curl 'http://127.0.0.1:8000/notes?q=milk&tag=shopping&prio=high'
```

Each filtered list keeps the same ordering: pinned notes first, then ascending `id` within each group. Sending a note without `tags` creates or replaces it with no tags; `PUT /notes/{id}` replaces the note's tags entirely, resets `pinned` to `false` when it is omitted, and resets `priority` to `medium` when it is omitted or `null`.

The implemented operations are:

- `GET /notes` — list notes, pinned first and then ascending `id`, optionally filtered by one exact tag, searched by title with `q`, and filtered by `prio`;
- `POST /notes` — create a note;
- `GET /notes/{id}` — retrieve a note;
- `PUT /notes/{id}` — replace a note;
- `DELETE /notes/{id}` — delete a note.
