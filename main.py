"""In-memory FastAPI implementation of the Notes API."""

from typing import Literal, Optional
from urllib.parse import unquote_plus

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, Field, TypeAdapter, ValidationError, field_validator

Priority = Literal["low", "medium", "high"]
_priority_adapter = TypeAdapter(Priority)


class NoteInput(BaseModel):
    """Fields supplied when creating or replacing a note."""

    priority: Priority = Field(default="medium", description="low, medium, or high")
    title: str = Field(..., min_length=1)
    content: str = Field(..., min_length=1)
    tags: list[str] = Field(default_factory=list)
    pinned: bool = False

    @field_validator("priority", mode="before")
    @classmethod
    def normalize_priority(cls, priority: object) -> object:
        """Trim priority and map null to the default; Literal rejects the rest."""

        if priority is None:
            return "medium"
        if isinstance(priority, str):
            return priority.strip()
        return priority

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, tags: list[str]) -> list[str]:
        """Reject empty tags and keep only the first occurrence of each value."""

        if any(not tag for tag in tags):
            raise ValueError("tags must be non-empty strings")
        return list(dict.fromkeys(tags))


class Note(NoteInput):
    """A note with its server-assigned identifier."""

    id: int


app = FastAPI(title="Notes API", version="0.1.0")

_notes: dict[int, Note] = {}
_next_id = 1


def note_or_404(note_id: int) -> Note:
    note = _notes.get(note_id)
    if note is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Note {note_id} was not found",
        )
    return note


def ascii_lower(value: str) -> str:
    """Lowercase the ASCII letters A-Z and leave every other character as-is."""

    return "".join(chr(ord(char) + 32) if "A" <= char <= "Z" else char for char in value)


def last_query_value(request: Request, name: str) -> tuple[bool, Optional[str]]:
    """Return whether a query parameter is present and its last raw value.

    A bare parameter such as ``?prio`` yields ``(True, None)``, while
    ``?prio=`` yields ``(True, "")``.
    """

    present = False
    value: Optional[str] = None
    query_string = request.scope.get("query_string", b"").decode(
        "utf-8", errors="replace"
    )
    for part in query_string.split("&"):
        if not part:
            continue
        raw_name, separator, raw_value = part.partition("=")
        if unquote_plus(raw_name) != name:
            continue
        present = True
        value = unquote_plus(raw_value) if separator else None
    return present, value


def validate_prio(value: str) -> Priority:
    """Validate one ``prio`` query value with FastAPI's validation response."""

    try:
        return _priority_adapter.validate_python(value.strip())
    except ValidationError as exc:
        errors = []
        for error in exc.errors():
            error = dict(error)
            error["loc"] = ("query", "prio") + tuple(error.get("loc", ()))
            errors.append(error)
        raise RequestValidationError(errors) from exc


@app.get("/notes", response_model=list[Note])
def list_notes(
    request: Request,
    tag: Optional[str] = None,
    q: Optional[str] = None,
    prio: Optional[str] = None,
) -> list[Note]:
    """Return pinned notes first, then the rest, with ascending id within each group.

    ``tag`` keeps notes carrying that exact tag. ``q`` keeps notes whose title
    contains it, ignoring case for the ASCII letters A-Z; surrounding whitespace
    is trimmed and an empty ``q`` applies no title filter. ``prio`` keeps notes
    with that priority after trimming; an invalid value returns 422.
    """

    present, raw_prio = last_query_value(request, "prio")
    if not present and prio is not None:
        present, raw_prio = True, prio
    priority_filter = None
    if present and raw_prio is not None:
        priority_filter = validate_prio(raw_prio)

    notes = sorted(_notes.values(), key=lambda note: (not note.pinned, note.id))
    if tag is not None:
        notes = [note for note in notes if tag in note.tags]
    title_filter = ascii_lower((q or "").strip())
    if title_filter:
        notes = [note for note in notes if title_filter in ascii_lower(note.title)]
    if priority_filter is not None:
        notes = [note for note in notes if note.priority == priority_filter]
    return notes


@app.post("/notes", response_model=Note, status_code=status.HTTP_201_CREATED)
def create_note(note_input: NoteInput) -> Note:
    """Create a note and assign it the next available identifier."""

    global _next_id

    note = Note(id=_next_id, **note_input.model_dump())
    _notes[note.id] = note
    _next_id += 1
    return note


@app.get("/notes/{note_id}", response_model=Note)
def get_note(note_id: int) -> Note:
    """Return one note by identifier."""

    return note_or_404(note_id)


@app.put("/notes/{note_id}", response_model=Note)
def update_note(note_id: int, note_input: NoteInput) -> Note:
    """Replace the priority, title, content, tags, and pinned flag of an existing note."""

    note_or_404(note_id)
    updated_note = Note(id=note_id, **note_input.model_dump())
    _notes[note_id] = updated_note
    return updated_note


@app.delete("/notes/{note_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_note(note_id: int) -> Response:
    """Delete one note."""

    note_or_404(note_id)
    del _notes[note_id]
    return Response(status_code=status.HTTP_204_NO_CONTENT)
