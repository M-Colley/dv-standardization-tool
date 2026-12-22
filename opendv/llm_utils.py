"""Utilities for local LLM-assisted DV name deduction.

These helpers keep inference optional and offline-first by relying on local
`transformers` models when available. They can also enrich prompts with project
context extracted from README files and PDFs found in a source folder.
"""

from __future__ import annotations

import gc
import hashlib
import io
import logging
import os
import re
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx
import yaml

from opendv._paths import SCHEMAS_DIR

logger = logging.getLogger(__name__)

DEFAULT_LOCAL_MODEL_CANDIDATES = [
    "google/gemma-4-E4B-it",
    "google/gemma-4-E2B-it",
]

# Approximate memory recommendations (FP16-ish inference envelope, incl. headroom).
MODEL_MIN_MEMORY_GB = {
    "google/gemma-4-E4B-it": 18.0,
    "google/gemma-4-E2B-it": 10.0
}
CUDA_MEMORY_HEADROOM_FACTOR = 0.9

# GPU memory a Gemma "E" model needs when its per-layer embedding table stays in
# CPU memory (``configure_cpu_ple``). E4B measured 10.4 GB on the GPU (2026-11-15).
CPU_PLE_MIN_MEMORY_GB = {
    "google/gemma-4-E4B-it": 12.0,
}


@dataclass(frozen=True)
class CpuPlePlacement:
    """Load a model with its per-layer embedding table (PLE) in CPU memory.

    ``weights_dir`` and ``tokenizer_dir`` are local snapshot folders (they may
    differ: the tokenizer and chat template can come from the pinned revision
    while the weights come from another cached snapshot). Everything but the
    table goes to ``device``; ``min_memory_gb`` is the GPU memory this placement
    needs, which ``select_local_model_candidates`` uses instead of the model's
    whole-model estimate in ``MODEL_MIN_MEMORY_GB``.
    """

    weights_dir: Path
    tokenizer_dir: Path
    device: str = "cuda:0"
    min_memory_gb: float = 12.0


# Placements set by ``configure_cpu_ple``; nothing is placed this way by default.
_CPU_PLE_PLACEMENTS: dict[str, CpuPlePlacement] = {}

README_PATTERNS = ("README", "README.md", "README.txt", "readme.md", "readme.txt")
DOI_PATTERN = re.compile(r"\b10\.\d{4,9}/[-._;()/:A-Z0-9]+", re.IGNORECASE)
PDF_LINK_PATTERN = re.compile(r'href=["\']([^"\']+\.pdf(?:\?[^"\']*)?)["\']', re.IGNORECASE)
DEFAULT_HTTP_TIMEOUT_S = 12
PDF_SECTION_HINTS = (
    "abstract",
    "introduction",
    "background",
    "method",
    "methods",
    "methodology",
    "study",
    "experiment",
    "participants",
    "materials",
    "measures",
    "measurements",
    "dependent variable",
    "dependent variables",
    "outcome",
    "outcomes",
    "results",
    "discussion",
    "questionnaire",
    "survey",
    "procedure",
    "evaluation",
)
PDF_MEASUREMENT_HINTS = (
    "measure",
    "metric",
    "variable",
    "rating",
    "score",
    "scale",
    "likert",
    "questionnaire",
    "survey",
    "response time",
    "completion time",
    "reaction time",
    "duration",
    "accuracy",
    "performance",
    "trust",
    "workload",
    "usability",
    "satisfaction",
    "acceptance",
    "mental demand",
    "effort",
    "comfort",
    "preference",
    "confidence",
    "nasa-tlx",
    "sus",
)
PDF_LOW_VALUE_HINTS = (
    "references",
    "bibliography",
    "acknowledgment",
    "acknowledgement",
)
DEFAULT_DV_SCHEMA_PATH = SCHEMAS_DIR / "standard_dv_mapping.yaml"


def _safe_read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _extract_text_from_pdf(path: Path) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
    except Exception:
        logger.debug("pypdf not available; skipping PDF extraction for %s", path)
        return ""

    try:
        reader = PdfReader(str(path))
    except Exception as exc:
        logger.warning("Failed to read PDF '%s': %s", path, exc)
        return ""

    pages: list[str] = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(pages)


def _extract_text_from_pdf_bytes(pdf_content: bytes) -> str:
    try:
        from pypdf import PdfReader  # type: ignore
    except Exception:
        return ""

    try:
        reader = PdfReader(io.BytesIO(pdf_content))
    except Exception:
        return ""

    pages: list[str] = []
    for page in reader.pages:
        try:
            pages.append(page.extract_text() or "")
        except Exception:
            continue
    return "\n".join(pages)


def _truncate_text(text: str, max_chars: int) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= max_chars:
        return text
    dropped_chars = len(text) - max_chars + 3
    logger.info(
        "Truncating context text from %d to %d chars (%d chars dropped).",
        len(text), max_chars, dropped_chars,
    )
    return text[: max_chars - 3] + "..."


def _normalize_multiline_text(text: str) -> str:
    normalized = (text or "").replace("\r\n", "\n").replace("\r", "\n")
    normalized = re.sub(r"[ \t]+\n", "\n", normalized)
    normalized = re.sub(r"\n{3,}", "\n\n", normalized)
    return normalized.strip()


def _split_long_block(block: str, target_chars: int = 900) -> list[str]:
    sentences = [
        sentence.strip()
        for sentence in re.split(r"(?<=[.!?])\s+", re.sub(r"\s+", " ", block).strip())
        if sentence.strip()
    ]
    if not sentences:
        return []

    if len(sentences) == 1:
        words = sentences[0].split()
        chunks: list[str] = []
        current_words: list[str] = []
        current_len = 0
        for word in words:
            word_len = len(word) + (1 if current_words else 0)
            if current_words and current_len + word_len > target_chars:
                chunks.append(" ".join(current_words))
                current_words = [word]
                current_len = len(word)
            else:
                current_words.append(word)
                current_len += word_len
        if current_words:
            chunks.append(" ".join(current_words))
        return chunks

    chunks = []
    current: list[str] = []
    current_len = 0
    for sentence in sentences:
        sentence_len = len(sentence) + (1 if current else 0)
        if current and current_len + sentence_len > target_chars:
            chunks.append(" ".join(current))
            current = [sentence]
            current_len = len(sentence)
        else:
            current.append(sentence)
            current_len += sentence_len
    if current:
        chunks.append(" ".join(current))
    return chunks


def _split_text_into_blocks(text: str, target_chars: int = 900) -> list[str]:
    normalized = _normalize_multiline_text(text)
    if not normalized:
        return []

    raw_blocks = [block.strip() for block in re.split(r"\n\s*\n", normalized) if block.strip()]
    if not raw_blocks:
        return []

    blocks: list[str] = []
    max_block_chars = int(target_chars * 1.35)
    for block in raw_blocks:
        compact = re.sub(r"\s+", " ", block).strip()
        if not compact:
            continue
        if len(compact) <= max_block_chars:
            blocks.append(compact)
            continue
        blocks.extend(_split_long_block(compact, target_chars=target_chars))
    return blocks


def _score_pdf_block(block: str, index: int) -> int:
    lower = block.lower()
    score = 0

    if index == 0:
        score += 1

    if len(block) <= 140 and any(hint in lower for hint in PDF_SECTION_HINTS):
        score += 4

    score += sum(3 for hint in PDF_SECTION_HINTS if hint in lower)
    score += sum(1 for hint in PDF_MEASUREMENT_HINTS if hint in lower)

    if re.search(r"\b(n\s*=\s*\d+|participants?|questionnaire|survey|likert|scale|measures?)\b", lower):
        score += 3
    if re.search(r"\b(dependent variable|outcome|metric|score|rating|time|duration|accuracy)\b", lower):
        score += 2

    if any(hint in lower for hint in PDF_LOW_VALUE_HINTS):
        score -= 4
    if re.search(r"\bet al\.\b", lower) and lower.count(";") >= 3:
        score -= 2

    return score


def _select_pdf_context_excerpt(text: str, max_chars: int = 3000) -> str:
    """Prefer measurement-relevant PDF sections, else fall back to full text."""
    normalized = _normalize_multiline_text(text)
    if not normalized:
        return ""

    blocks = _split_text_into_blocks(normalized)
    if not blocks:
        return _truncate_text(normalized, max_chars)

    ranked = sorted(
        ((_score_pdf_block(block, index), index, block) for index, block in enumerate(blocks)),
        key=lambda item: (-item[0], item[1]),
    )
    positive = [item for item in ranked if item[0] > 0]
    if not positive:
        return _truncate_text(normalized, max_chars)

    selected: list[tuple[int, str]] = []
    skipped_blocks = 0
    used_chars = 0
    for _, index, block in positive:
        separator_len = 2 if selected else 0
        projected_len = used_chars + separator_len + len(block)
        if selected and projected_len > max_chars:
            skipped_blocks += 1
            continue
        selected.append((index, block))
        used_chars = projected_len
        if used_chars >= max_chars or len(selected) >= 4:
            skipped_blocks += len(positive) - len(selected) - skipped_blocks
            break

    if skipped_blocks > 0:
        logger.info(
            "PDF context selection: used %d of %d relevant blocks (%d skipped due to size limit).",
            len(selected), len(positive), skipped_blocks,
        )

    if not selected:
        return _truncate_text(normalized, max_chars)

    selected.sort(key=lambda item: item[0])
    return _truncate_text("\n\n".join(block for _, block in selected), max_chars)


def _dedupe_case_insensitive(values: Iterable[str]) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for value in values:
        text = str(value).strip()
        if not text:
            continue
        lowered = text.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        ordered.append(text)
    return ordered


@lru_cache(maxsize=4)
def _load_candidate_schema_metadata(schema_path: str = str(DEFAULT_DV_SCHEMA_PATH)) -> dict[str, dict[str, object]]:
    path = Path(schema_path)
    if not path.is_file():
        return {}

    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    except OSError:
        return {}

    metadata: dict[str, dict[str, object]] = {}
    for entry in data.get("dvs", []):
        if not isinstance(entry, dict):
            continue
        canonical = str(entry.get("id", "")).strip()
        if not canonical:
            continue
        measurement = entry.get("measurement") if isinstance(entry.get("measurement"), dict) else {}
        metadata[canonical] = {
            "label": str(entry.get("label", "")).strip(),
            "cluster": str(entry.get("cluster", "")).strip(),
            "category": str(measurement.get("category", "")).strip(),
            "direction": str(measurement.get("direction", "")).strip(),
            "aliases": [str(alias).strip() for alias in (entry.get("aliases") or []) if str(alias).strip()],
            "instruments": [
                str(instrument).strip()
                for instrument in entry.get("instruments", [])
                if str(instrument).strip()
            ],
            "notes": str(entry.get("notes", "")).strip(),
        }
    return metadata


def _format_candidate_reference(
    candidates: Iterable[str], query: str | None = None, schema_path: str | Path | None = None
) -> str:
    """One reference line per candidate DV (label, cluster, aliases, ...).

    Aliases equal to the column being asked about (ignoring case) are left
    out. In the pipeline such a column is mapped before the LLM is asked, so
    nothing changes there; in the leave-alias-out benchmark the held-out alias
    would otherwise be printed next to the correct answer (until 2026-11-04
    for 86 of 265 E1 and 216 of 300 E2 items). ``schema_path`` reads the
    definitions from another DV schema file (the schema-stability benchmark).
    """
    metadata = _load_candidate_schema_metadata(str(schema_path or DEFAULT_DV_SCHEMA_PATH))
    lines: list[str] = []
    hidden = str(query).strip().lower() if query is not None else None

    for candidate in candidates:
        record = metadata.get(candidate)
        if not record:
            lines.append(f"- {candidate}")
            continue

        parts = [candidate]
        label = str(record.get("label", "")).strip()
        cluster = str(record.get("cluster", "")).strip()
        category = str(record.get("category", "")).strip()
        direction = str(record.get("direction", "")).strip()
        aliases = [
            str(alias) for alias in record.get("aliases", [])
            if hidden is None or str(alias).strip().lower() != hidden
        ][:3]
        instruments = [str(instrument) for instrument in record.get("instruments", [])][:2]
        notes = _truncate_text(str(record.get("notes", "")).strip(), 120) if record.get("notes") else ""

        if label:
            parts.append(f"label={label}")
        if cluster:
            parts.append(f"cluster={cluster}")
        if category:
            parts.append(f"category={category}")
        if direction:
            parts.append(f"direction={direction}")
        if aliases:
            parts.append(f"aliases={', '.join(aliases)}")
        if instruments:
            parts.append(f"instruments={', '.join(instruments)}")
        if notes:
            parts.append(f"notes={notes}")

        lines.append("- " + " | ".join(parts))

    return "\n".join(lines)


def _summarize_items(label: str, values: Iterable[str], max_items: int = 4) -> str | None:
    items = _dedupe_case_insensitive(values)
    if not items:
        return None

    preview = items[:max_items]
    suffix = f", +{len(items) - max_items} more" if len(items) > max_items else ""
    return f"{label}: {', '.join(preview)}{suffix}"


def _detect_available_memory_gb() -> float | None:
    """Best-effort memory detection for local model suitability checks."""
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            mem = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            return float(mem)
    except Exception:
        pass

    try:
        import psutil  # type: ignore

        return float(psutil.virtual_memory().total / (1024 ** 3))
    except Exception:
        return None


def _detect_cuda_memory_gb() -> float | None:
    """Best-effort CUDA memory detection for strict GPU-fit checks."""
    try:
        import torch  # type: ignore

        if torch.cuda.is_available():
            mem = torch.cuda.get_device_properties(0).total_memory / (1024 ** 3)
            return float(mem)
    except Exception:
        return None
    return None


def _estimate_model_min_memory_gb(model_name: str) -> float:
    """Estimate minimum memory for unknown model ids from a common `xB` pattern.

    A model configured with ``configure_cpu_ple`` needs only its placement's GPU memory.
    """
    placement = _CPU_PLE_PLACEMENTS.get(model_name)
    if placement is not None:
        return placement.min_memory_gb
    known = MODEL_MIN_MEMORY_GB.get(model_name)
    if known is not None:
        return known

    match = re.search(r"(\d+(?:\.\d+)?)\s*[bB]\b", model_name)
    if not match:
        return 8.0

    params_in_billions = float(match.group(1))
    return max(4.0, params_in_billions * 2.5)


def select_local_model_candidates(
    preferred_models: list[str] | None = None,
) -> list[str]:
    """Return candidate models filtered by available memory.

    Override with `DV_LLM_MODELS` (comma-separated model ids) for explicit control.
    The memory filter applies to the override and to ``preferred_models`` too; a
    model either names that does not fit is dropped with a warning (once per
    model). ``configure_cpu_ple`` lowers a Gemma "E" model's requirement to what
    it needs with its per-layer embeddings on the CPU.
    """
    override = os.getenv("DV_LLM_MODELS", "").strip()
    candidates = (
        [m.strip() for m in override.split(",") if m.strip()]
        if override
        else (preferred_models or DEFAULT_LOCAL_MODEL_CANDIDATES)
    )
    if not candidates:
        return []

    cuda_memory = _detect_cuda_memory_gb()
    available_memory = (
        cuda_memory * CUDA_MEMORY_HEADROOM_FACTOR
        if cuda_memory is not None
        else _detect_available_memory_gb()
    )
    if available_memory is None:
        # Unknown machine profile: keep full ordered fallback list.
        return list(candidates)

    filtered = [
        model_name
        for model_name in candidates
        if available_memory >= _estimate_model_min_memory_gb(model_name)
    ]
    if override or preferred_models:
        for model_name in candidates:
            if model_name not in filtered and model_name not in _WARNED_DROPPED_MODELS:
                _WARNED_DROPPED_MODELS.add(model_name)
                logger.warning(
                    "LLM %s was requested but needs about %.0f GB and %.1f GB are available; it is not used%s.",
                    model_name, _estimate_model_min_memory_gb(model_name), available_memory,
                    " (configure_cpu_ple keeps its per-layer embeddings on the CPU)"
                    if model_name in CPU_PLE_MIN_MEMORY_GB else "",
                )
    return filtered


# Requested models already reported as not fitting (select_local_model_candidates).
_WARNED_DROPPED_MODELS: set[str] = set()


def _extract_dois(text: str) -> list[str]:
    seen: set[str] = set()
    ordered: list[str] = []
    for match in DOI_PATTERN.findall(text or ""):
        cleaned = match.strip().rstrip(".,);]")
        lowered = cleaned.lower()
        if lowered in seen:
            continue
        seen.add(lowered)
        ordered.append(cleaned)
    return ordered


def _http_get(url: str, timeout_s: int = DEFAULT_HTTP_TIMEOUT_S) -> tuple[bytes, str]:
    headers = {
        "User-Agent": "OpenDV-HCI/1.0 (+https://github.com)",
        "Accept": "text/html,application/pdf;q=0.9,*/*;q=0.8",
    }
    with httpx.Client(timeout=timeout_s, follow_redirects=True) as client:
        response = client.get(url, headers=headers)
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "")
        return response.content, content_type


def _resolve_pdf_url(base_url: str, href: str) -> str:
    if href.startswith("http://") or href.startswith("https://"):
        return href
    if href.startswith("//"):
        return f"https:{href}"
    return urljoin(base_url, href)


def _fetch_pdf_text_from_url(url: str, max_chars: int = 3000) -> str:
    try:
        landing_payload, landing_content_type = _http_get(url)
    except Exception:
        return ""

    if "application/pdf" in landing_content_type.lower():
        return _select_pdf_context_excerpt(
            _extract_text_from_pdf_bytes(landing_payload),
            max_chars=max_chars,
        )

    landing_text = landing_payload.decode("utf-8", errors="ignore")
    candidates = PDF_LINK_PATTERN.findall(landing_text)

    for href in candidates[:5]:
        pdf_url = _resolve_pdf_url(url, href)
        try:
            pdf_payload, pdf_content_type = _http_get(pdf_url)
        except Exception:
            continue
        if "application/pdf" not in pdf_content_type.lower() and not pdf_url.lower().endswith(".pdf"):
            continue
        text = _extract_text_from_pdf_bytes(pdf_payload)
        if text:
            return _select_pdf_context_excerpt(text, max_chars=max_chars)

    return ""


def _fetch_pdf_text_from_doi(doi: str, max_chars: int = 3000) -> str:
    return _fetch_pdf_text_from_url(f"https://doi.org/{doi}", max_chars=max_chars)


def _cached_fetch(fetch: Callable[[str], str], target: str, cache_dir: str | Path | None) -> str:
    """Remote PDF text for *target*, kept on disk once fetched.

    Publisher pages change between requests (cookie walls, rotating PDF
    links), so a live fetch can give a rerun a different prompt: one run of
    the confirmatory test got another PDF excerpt for the same DOI and
    changed 41 answers. The first non-empty text is stored in a
    ``joblib.Memory`` cache under *cache_dir* and reused; an empty result (a
    failed fetch) is retried on the next run instead of being frozen.
    """
    if cache_dir is None:
        return fetch(target)
    from joblib import Memory

    cached = Memory(str(cache_dir), verbose=0).cache(fetch)
    if cached.check_call_in_cache(target):
        text = cached(target)
        if text:
            return text
    text, _ = cached.call(target)
    return text


def context_fingerprint(context: str) -> str:
    """Short SHA-256 of a prompt context, recorded so reruns can be compared."""
    return hashlib.sha256(context.encode("utf-8")).hexdigest()[:16]


def collect_repository_context(
    source_root: str | Path,
    max_chars: int = 6000,
    explicit_dois: Iterable[str] | None = None,
    explicit_pdf_urls: Iterable[str] | None = None,
    extra_context: Iterable[str] | None = None,
    cache_dir: str | Path | None = None,
) -> str:
    """Collect textual context from README + PDFs in a folder tree.

    Also attempts DOI-based online PDF retrieval when a DOI appears in local
    context so model prompting can include manuscript context where possible.

    Args:
        source_root: Folder to scan.
        max_chars: Maximum total characters returned.
        explicit_dois: DOI values supplied externally (e.g., manifest metadata).
        explicit_pdf_urls: PDF URLs supplied externally.
        extra_context: Additional free-text context to pass to the prompt.
        cache_dir: Where fetched remote PDF text is kept so reruns see the
            same context (``_cached_fetch``); ``None`` fetches live.
    """
    root = Path(source_root)
    snippets: list[str] = []
    readme_names: list[str] = []
    local_pdf_names: list[str] = []
    fetched_doi_pdfs: list[str] = []
    fetched_explicit_pdfs: list[str] = []
    supplied_notes = _dedupe_case_insensitive(extra_context or [])

    if supplied_notes:
        snippets.append("[SOURCE_CONTEXT]\n" + "\n".join(supplied_notes))

    if root.exists() and root.is_dir():
        # Prefer top-level README variants first for concise project context.
        for name in README_PATTERNS:
            candidate = root / name
            if candidate.is_file():
                content = _safe_read_text(candidate)
                if content:
                    readme_names.append(candidate.name)
                    snippets.append(f"[README:{candidate.name}]\n{content}")
                break

        # Include PDFs from top-level and one level deep (common artifact layout).
        pdf_files = sorted({*root.glob("*.pdf"), *root.glob("*/*.pdf")})
        for pdf in pdf_files:
            content = _select_pdf_context_excerpt(_extract_text_from_pdf(pdf))
            if content:
                local_pdf_names.append(str(pdf.relative_to(root).as_posix()))
                snippets.append(f"[PDF:{pdf.name}]\n{content}")

    discovered_dois: list[str] = []
    for candidate in explicit_dois or []:
        discovered_dois.extend(_extract_dois(str(candidate)))
    discovered_dois.extend(_extract_dois("\n\n".join(snippets)))
    discovered_dois = _dedupe_case_insensitive(discovered_dois)

    for doi in discovered_dois[:3]:
        remote_pdf_text = _cached_fetch(_fetch_pdf_text_from_doi, doi, cache_dir)
        if remote_pdf_text:
            fetched_doi_pdfs.append(doi)
            snippets.append(f"[DOI_PDF:{doi}]\n{remote_pdf_text}")

    explicit_pdf_urls = _dedupe_case_insensitive(explicit_pdf_urls or [])
    for pdf_url in explicit_pdf_urls[:3]:
        remote_pdf_text = _cached_fetch(_fetch_pdf_text_from_url, pdf_url, cache_dir)
        if remote_pdf_text:
            fetched_explicit_pdfs.append(pdf_url)
            snippets.append(f"[REMOTE_PDF:{pdf_url}]\n{remote_pdf_text}")

    summary_lines = ["[CONTEXT_SUMMARY]"]
    for line in (
        _summarize_items("Source notes", supplied_notes, max_items=2),
        _summarize_items("README files", readme_names),
        _summarize_items("Local PDFs", local_pdf_names),
        _summarize_items("Detected DOIs", discovered_dois),
        _summarize_items("Fetched DOI PDFs", fetched_doi_pdfs),
        _summarize_items("Explicit PDF URLs", explicit_pdf_urls, max_items=2),
        _summarize_items("Fetched explicit PDFs", fetched_explicit_pdfs, max_items=2),
    ):
        if line:
            summary_lines.append(line)

    if len(summary_lines) == 1 and not snippets:
        return ""

    summary_text = "\n".join(summary_lines)
    if not snippets:
        return _truncate_text(summary_text, max_chars=max_chars)

    remaining_chars = max_chars - len(summary_text) - 2
    if remaining_chars <= 0:
        return _truncate_text(summary_text, max_chars=max_chars)

    body_text = _truncate_text("\n\n".join(snippets), max_chars=remaining_chars)
    return f"{summary_text}\n\n{body_text}"


# Single-slot pipeline cache. We deliberately do NOT use lru_cache(maxsize>1)
# here: each cached transformers pipeline pins gigabytes of model weights in
# RAM/VRAM and never releases them. On a 32 GB host, holding two candidate
# models simultaneously (e.g. two gemma-4 variants tried in fallback order)
# is enough to OOM. Instead we keep at most one pipeline live and explicitly
# release the previous one when a different model is requested.
_PIPELINE_CACHE: dict[str, Any] = {}


def _release_torch_memory() -> None:
    """Best-effort release of CUDA memory held by torch tensors.

    No-op when torch or CUDA is unavailable.
    """
    try:
        import torch  # type: ignore

        if hasattr(torch, "cuda") and torch.cuda.is_available():
            torch.cuda.empty_cache()
    except Exception:  # noqa: BLE001 - cleanup must never raise
        pass


def _clear_pipeline_cache() -> None:
    """Drop the cached generation pipeline and reclaim its memory.

    Public for callers that finish a batch run and want to free model RAM
    before kicking off subsequent work. Safe to call when nothing is cached.
    """
    if not _PIPELINE_CACHE:
        _release_torch_memory()
        return
    _PIPELINE_CACHE.clear()
    gc.collect()
    _release_torch_memory()


# Every model loaded in this process, in load order (recorded in run_summary).
_MODELS_USED: dict[str, None] = {}


def models_used() -> list[str]:
    """Model ids the LLM fallback loaded in this process."""
    return list(_MODELS_USED)


# Generation calls that raised (e.g. CUDA out of memory on a shared GPU), in
# order. Such a column gets no suggestion, which would otherwise be
# indistinguishable from the model abstaining; callers report the count.
_GENERATION_ERRORS: list[dict[str, str]] = []


def generation_errors() -> list[dict[str, str]]:
    """Failed LLM generation calls in this process (model, column, error)."""
    return list(_GENERATION_ERRORS)


def _generate(
    model_name: str, prompt: str, num_samples: int = 1, temperature: float = 1.0, sample_seed: int = 0
) -> list[str]:
    """Generated texts for ``prompt``: one greedy answer, or ``num_samples`` sampled ones."""
    generator = _get_text_generation_pipeline(model_name)
    tokenizer = getattr(generator, "tokenizer", None)
    chat_template = getattr(tokenizer, "chat_template", None) if tokenizer else None
    if chat_template:
        model_input = tokenizer.apply_chat_template(
            [{"role": "user", "content": prompt}],
            add_generation_prompt=True,
            tokenize=False,
        )
    else:
        model_input = prompt
    if num_samples <= 1:
        output = generator(
            model_input,
            max_new_tokens=64,
            do_sample=False,
            return_full_text=False,
        )
        return [output[0].get("generated_text", "")]
    # Self-consistency: num_samples sampled answers to one prompt. The seed is
    # set before every call, so an identical prompt draws identical samples.
    try:
        import torch  # type: ignore

        torch.manual_seed(int(sample_seed))
    except ImportError:
        pass
    output = generator(
        model_input,
        max_new_tokens=64,
        do_sample=True,
        temperature=float(temperature),
        num_return_sequences=int(num_samples),
        return_full_text=False,
    )
    return [item.get("generated_text", "") for item in output]


def _get_text_generation_pipeline(model_name: str):
    """Return a (single-slot cached) text-generation pipeline for `model_name`.

    Loading a new model evicts and frees the previously cached pipeline
    before instantiating the next one — see `_PIPELINE_CACHE` comment for
    rationale. The cache key is the model id; the function signature is
    preserved for backwards-compatible mocking in tests.
    """
    cached = _PIPELINE_CACHE.get(model_name)
    if cached is not None:
        return cached

    # Different model requested — drop the previous pipeline first so its
    # weights are eligible for GC before we allocate the next one.
    if _PIPELINE_CACHE:
        _PIPELINE_CACHE.clear()
        gc.collect()
        _release_torch_memory()

    placement = _CPU_PLE_PLACEMENTS.get(model_name)
    if placement is not None:
        new_pipeline = _load_cpu_ple_pipeline(placement)
    else:
        from transformers import pipeline  # type: ignore

        new_pipeline = pipeline(
            "text-generation",
            model=model_name,
            tokenizer=model_name,
            device_map="auto",
        )
    _PIPELINE_CACHE[model_name] = new_pipeline
    _MODELS_USED.setdefault(model_name, None)
    return new_pipeline


def configure_cpu_ple(
    model_id: str,
    weights_dir: str | Path,
    tokenizer_dir: str | Path,
    device: str = "cuda:0",
    min_memory_gb: float | None = None,
) -> CpuPlePlacement:
    """Load ``model_id`` with its per-layer embedding table in CPU memory from now on.

    For Gemma "E" models whose whole bf16 weights do not fit the GPU: gemma-4-E4B-it
    is 8.0 B parameters (16 GB), 2.8 B of them the per-layer embeddings, a table
    that is only looked up. ``min_memory_gb`` defaults to ``CPU_PLE_MIN_MEMORY_GB``;
    a model without an entry there needs it given. Drops a cached pipeline of the
    model, so the next call loads it with this placement.
    """
    if min_memory_gb is None:
        if model_id not in CPU_PLE_MIN_MEMORY_GB:
            raise ValueError(f"no GPU memory estimate for {model_id} with CPU per-layer embeddings; pass min_memory_gb")
        min_memory_gb = CPU_PLE_MIN_MEMORY_GB[model_id]
    placement = CpuPlePlacement(Path(weights_dir), Path(tokenizer_dir), device, float(min_memory_gb))
    _CPU_PLE_PLACEMENTS[model_id] = placement
    if model_id in _PIPELINE_CACHE:
        _clear_pipeline_cache()
    return placement


def cpu_ple_placement(model_id: str) -> CpuPlePlacement | None:
    """The placement ``configure_cpu_ple`` set for ``model_id`` (None: the normal load)."""
    return _CPU_PLE_PLACEMENTS.get(model_id)


def clear_cpu_ple(model_id: str | None = None) -> None:
    """Undo ``configure_cpu_ple`` for one model, or for every model."""
    removed = [model_id] if model_id else list(_CPU_PLE_PLACEMENTS)
    for name in removed:
        _CPU_PLE_PLACEMENTS.pop(name, None)
    if any(name in _PIPELINE_CACHE for name in removed):
        _clear_pipeline_cache()


def place_per_layer_embeddings_on_cpu(model: Any, device: str) -> Any:
    """Move ``model`` to ``device`` except its per-layer embedding table, which stays on the CPU.

    The table's lookups run on the CPU and their result moves to the device of the
    token ids. A lookup is a gather and the embedding's scale is applied
    elementwise, so the numbers are those of the model held wholly on ``device``
    (checked on gemma-4-E2B-it: bit-identical logits). Returns the model.
    """
    import torch  # type: ignore

    owners = [
        module for module in model.modules()
        if isinstance(getattr(module, "embed_tokens_per_layer", None), torch.nn.Module)
    ]
    if len(owners) != 1:
        raise ValueError(f"expected one per-layer embedding table (embed_tokens_per_layer), found {len(owners)}")
    owner = owners[0]
    table = owner.embed_tokens_per_layer.to("cpu")

    class CpuLookup(torch.nn.Module):
        def __init__(self, embedding: torch.nn.Module) -> None:
            super().__init__()
            self.__dict__["embedding"] = embedding  # not a submodule: .to() leaves it on the CPU

        def forward(self, input_ids: torch.Tensor) -> torch.Tensor:
            return self.embedding(input_ids.to("cpu")).to(input_ids.device)

    owner.embed_tokens_per_layer = None
    model.to(device)
    owner.embed_tokens_per_layer = CpuLookup(table)
    return model


def _load_cpu_ple_pipeline(placement: CpuPlePlacement):
    """A text-generation pipeline of the model in ``placement`` (bf16, PLE on the CPU)."""
    import torch  # type: ignore
    from transformers import AutoModelForCausalLM, AutoTokenizer, pipeline  # type: ignore

    tokenizer = AutoTokenizer.from_pretrained(placement.tokenizer_dir)
    model = AutoModelForCausalLM.from_pretrained(placement.weights_dir, dtype=torch.bfloat16, device_map="cpu")
    place_per_layer_embeddings_on_cpu(model, placement.device)
    model.eval()
    return pipeline("text-generation", model=model, tokenizer=tokenizer)


def install_cpu_ple_pipeline(
    model_id: str, weights_dir: str | Path, tokenizer_dir: str | Path, device: str = "cuda:0"
) -> Any:
    """``configure_cpu_ple`` and load the pipeline now (it fills the single-slot cache)."""
    configure_cpu_ple(model_id, weights_dir, tokenizer_dir, device)
    return _get_text_generation_pipeline(model_id)


def build_mapping_prompt(
    raw_column_name: str,
    candidates: list[str],
    context: str = "",
    schema_path: str | Path | None = None,
) -> str:
    """The prompt that asks the LLM to map one column to one of ``candidates`` (in their order)."""
    candidate_reference = _format_candidate_reference(candidates, query=raw_column_name, schema_path=schema_path)
    prompt = (
        "You standardize HCI dependent variable columns into canonical identifiers.\n"
        "Choose exactly one identifier from the candidate list. Do not invent new identifiers.\n\n"
        "Decision rules:\n"
        "1. Match the measured human outcome or construct, not superficial token overlap.\n"
        "2. Use README, DOI, PDF, questionnaire, and instrument evidence when available.\n"
        "3. Prefer construct-level outcomes such as trust, workload, usability, safety, time, accuracy, "
        "or acceptance.\n"
        "4. Treat identifiers, timestamps, frame counters, coordinates, raw sensor channels, scenario codes, "
        "and logging fields as weak evidence. "
        "Do not map them to a candidate unless the source context clearly says they operationalize that construct.\n"
        "5. A clock timestamp is not a task duration unless the study context explicitly says it is an "
        "outcome measure.\n"
        "6. If multiple candidates seem plausible, choose the one best supported by construct wording, "
        "instrument names, and manuscript context.\n\n"
        f"Raw column name: {raw_column_name}\n"
        "Candidate reference:\n"
        f"{candidate_reference}\n"
    )
    if context:
        prompt += (
            "\nSource context:\n"
            "Use the evidence below to infer what the column actually measures. "
            "Pay special attention to DOI, PDF, manuscript, README, instrument, and measure descriptions.\n"
            f"\nRepository context:\n{context}\n"
        )
    prompt += "\nRespond with only one canonical identifier from the candidate reference above."
    return prompt


def majority_vote(answers: Iterable[str | None], candidates: list[str]) -> str | None:
    """Most frequent answer; ties go to the candidate listed first, "no answer" (None) last."""
    answers = list(answers)
    if not answers:
        return None
    counts = Counter(answers)
    best = max(counts.values())
    rank = {candidate: index for index, candidate in enumerate(candidates)}
    tied = [answer for answer, count in counts.items() if count == best]
    return min(tied, key=lambda answer: (answer is None, rank.get(answer, len(rank)) if answer else 0))


VOTE_RULES = ("majority", "unanimous")


def shuffle_candidates(candidates: list[str], column: str, seed: int) -> list[str]:
    """The candidates in a random order fixed by ``seed`` and the column name.

    The generator is seeded by the SHA-256 of both, so a column keeps its order
    for a given seed however the other columns are asked (the schema-stability
    benchmark's ``candidate_order`` perturbation and the order votes).
    """
    import numpy as np

    digest = hashlib.sha256(f"{seed}\x1f{column}".encode()).digest()
    rng = np.random.default_rng(int.from_bytes(digest[:8], "little"))
    return [candidates[i] for i in rng.permutation(len(candidates))]


def candidate_orders(candidates: list[str], column: str, vote_seeds: Iterable[int]) -> list[list[str]]:
    """The orders an order vote asks in: as given (retrieval rank), then one shuffle per seed."""
    return [list(candidates), *(shuffle_candidates(list(candidates), column, seed) for seed in vote_seeds)]


def vote_over_orders(answers: list[str | None], candidates: list[str], rule: str = "majority") -> str | None:
    """Combine the answers to the same shortlist listed in several orders.

    ``majority``: :func:`majority_vote` (ties go to the candidate ranked first in
    ``candidates``, "no answer" last). ``unanimous``: the common answer if every
    order gave the same one, otherwise None (abstain).
    """
    if rule == "majority":
        return majority_vote(answers, candidates)
    if rule == "unanimous":
        return answers[0] if answers and all(answer == answers[0] for answer in answers) else None
    raise ValueError(f"vote rule must be one of {VOTE_RULES}, got {rule!r}")


def deduce_standard_name_with_local_llm(
    raw_column_name: str,
    canonical_candidates: Iterable[str],
    source_root: str | Path | None = None,
    preferred_models: list[str] | None = None,
    repository_context: str | None = None,
    schema_path: str | Path | None = None,
    num_samples: int = 1,
    temperature: float = 1.0,
    sample_seed: int = 0,
    vote_seeds: Iterable[int] = (),
    vote_rule: str = "majority",
) -> str | None:
    """Infer the most appropriate canonical DV id from a local LLM.

    Returns one candidate from `canonical_candidates` when possible.
    Generation is greedy; ``num_samples > 1`` instead samples that many
    answers (``temperature``, ``sample_seed``) and returns their majority
    (:func:`majority_vote`; self-consistency). ``schema_path`` reads the
    candidates' definitions from another DV schema file.

    ``vote_seeds`` asks again with the candidates listed in one random order
    per seed (:func:`candidate_orders`; the given order is asked first) and
    combines the answers with ``vote_rule`` (:func:`vote_over_orders`).
    """
    candidates = [str(c).strip() for c in canonical_candidates if str(c).strip()]
    if not raw_column_name or not candidates:
        return None
    vote_seeds = tuple(vote_seeds)
    if vote_seeds:
        if num_samples > 1:
            raise ValueError("order votes and sampled answers cannot be combined")
        answers = [
            deduce_standard_name_with_local_llm(
                raw_column_name, order, source_root, preferred_models, repository_context, schema_path
            )
            for order in candidate_orders(candidates, str(raw_column_name), vote_seeds)
        ]
        return vote_over_orders(answers, candidates, vote_rule)

    model_list = select_local_model_candidates(preferred_models=preferred_models)
    context = repository_context
    if context is None:
        context = collect_repository_context(source_root) if source_root else ""

    prompt = build_mapping_prompt(raw_column_name, candidates, context, schema_path)
    sampling = {"num_samples": num_samples, "temperature": temperature, "sample_seed": sample_seed}

    for model_name in model_list:
        try:
            try:
                texts = _generate(model_name, prompt, **sampling)
            except Exception as exc:
                if type(exc).__name__ != "OutOfMemoryError":
                    raise
                # Shared GPU: free cached blocks and try once more.
                _release_torch_memory()
                texts = _generate(model_name, prompt, **sampling)
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}".splitlines()[0][:300]
            _GENERATION_ERRORS.append({"model": model_name, "column": str(raw_column_name), "error": error})
            logger.warning("LLM generation failed for '%s' (model %s): %s", raw_column_name, model_name, error)
            _release_torch_memory()
            continue

        text = texts[0] if texts else ""
        if num_samples <= 1:
            answer = _extract_candidate_from_llm_output(text, candidates)
        else:
            answer = majority_vote([_extract_candidate_from_llm_output(t, candidates) for t in texts], candidates)
        if answer:
            logger.debug(
                "LLM deduction: '%s' -> '%s' (model=%s, raw=%r)",
                raw_column_name, answer, model_name, text[:120],
            )
            return answer
        logger.debug(
            "LLM deduction produced no matching candidate for '%s' (model=%s, raw=%r)",
            raw_column_name, model_name, text[:160],
        )

    return None


def _extract_candidate_from_llm_output(text: str, candidates: list[str]) -> str | None:
    """Find the best candidate ID inside an LLM response.

    Models often wrap the answer ("Best match: `trust_rating`", "The answer is
    trust_rating because..."), so substring search beats first-line equality.
    When several candidates appear, prefer the longest match — it is the most
    specific and least likely to be a token-overlap artefact (e.g. ``trust`` vs
    ``trust_rating``).
    """
    if not text:
        return None

    body = text.strip()
    if not body:
        return None

    body_lower = body.lower()
    matches: list[tuple[int, str]] = []
    for candidate in candidates:
        needle = candidate.lower()
        if not needle:
            continue
        position = body_lower.find(needle)
        if position != -1:
            matches.append((len(candidate), candidate))

    if matches:
        matches.sort(key=lambda item: (-item[0], item[1]))
        return matches[0][1]

    first_line = body.splitlines()[0].strip().strip("` ")
    if first_line in candidates:
        return first_line

    normalized_answer = re.sub(r"[^a-z0-9_]+", "", first_line.lower())
    for candidate in candidates:
        if normalized_answer == re.sub(r"[^a-z0-9_]+", "", candidate.lower()):
            return candidate

    return None

