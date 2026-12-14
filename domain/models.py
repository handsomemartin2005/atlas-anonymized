
from dataclasses import dataclass, field
from typing import List, Dict, Any, Optional

@dataclass
class Evidence:
    repo: str
    source: str
    file_path: str = ""
    span: Optional[str] = None
    score: float = 0.0
    extra: Dict[str, Any] = field(default_factory=dict)
