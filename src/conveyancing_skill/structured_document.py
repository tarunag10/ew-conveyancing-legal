"""Provider-neutral, serialisable evidence, never verified legal findings."""
from __future__ import annotations
from dataclasses import asdict, dataclass, field
from typing import Optional

@dataclass
class Box:
    x0: float
    top: float
    x1: float
    bottom: float

@dataclass
class Element:
    kind: str
    text: str = ''
    bbox: Optional[Box] = None
    rows: list[list[Optional[str]]] = field(default_factory=list)
    cell_boxes: list[list[Optional[Box]]] = field(default_factory=list)
    detection: Optional[str] = None

@dataclass
class Page:
    number: int
    width: float
    height: float
    elements: list[Element] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    visual_inspection_required: bool = True
    ocr_may_be_required: bool = False
    rotation: int = 0
    reading_order: str = 'geometric_top_to_bottom_approximation'

@dataclass
class StructuredDocument:
    file_name: str
    sha256: str
    provider: str
    provider_version: str
    pages: list[Page]
    warnings: list[str] = field(default_factory=list)
    schema_version: str = '1.1'
    coordinate_system: str = 'PDF points; top-origin media-box coordinates; verify crop and rotation against original'
    legal_status: str = 'UNVERIFIED EXTRACTION: inspect original; missing text is not evidence of absent provisions'

    def to_dict(self) -> dict:
        return asdict(self)
