"""Shared data models."""

from __future__ import annotations

from dataclasses import dataclass

KIND_TEXT = "text"
KIND_LINK = "link"
KIND_IMAGE = "image"
KIND_CODE = "code"
KIND_PATH = "path"
KIND_COLOR = "color"
KIND_NUMBER = "number"
KIND_MAIL = "mail"

KIND_LABELS: dict[str, str] = {
    KIND_TEXT: "Text",
    KIND_LINK: "Link",
    KIND_IMAGE: "Image",
    KIND_CODE: "Code",
    KIND_COLOR: "Color",
    KIND_NUMBER: "Number",
    KIND_MAIL: "Mails",
    KIND_PATH: "File path",
}

ALL_KINDS: tuple[str, ...] = (
    KIND_TEXT,
    KIND_LINK,
    KIND_IMAGE,
    KIND_CODE,
    KIND_COLOR,
    KIND_NUMBER,
    KIND_MAIL,
    KIND_PATH,
)


@dataclass(slots=True)
class ClipboardItem:
    """One saved clipboard entry."""

    id: int
    kind: str
    content: str
    image_path: str | None
    size: int
    pinned: bool
    created_at: float

    @property
    def kind_label(self) -> str:
        return KIND_LABELS.get(self.kind, "Text")

    @property
    def preview(self) -> str:
        """One-line preview text for cards."""
        if self.kind == KIND_IMAGE:
            return "Image"
        collapsed = " ".join(self.content.split())
        if not collapsed:
            return "(empty)"
        return collapsed
