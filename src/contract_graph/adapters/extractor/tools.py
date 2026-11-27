import base64
from io import BytesIO
from pathlib import Path

from langchain.messages import ToolMessage
from langchain.tools import ToolRuntime, tool
from langgraph.types import Command
from pydantic import BaseModel
from pypdf import PdfReader, PdfWriter

from contract_graph.adapters.extractor.state import ExtractorContext


@tool
def read_pdf(offset: int = 1, limit: int = 5, runtime: ToolRuntime[ExtractorContext] = None):
    """Reads a PDF file and returns the specified range of pages as a base64 encoded string

    Args:
        offset (int): The starting page number to read from, default is 1.
        limit (int): The maximum number of pages to read, default is 5.
    """
    source = runtime.context.input_file_path
    file_name = f"{Path(source).stem}_pages_{offset}-{offset + limit - 1}.pdf"
    reader = PdfReader(source)
    writer = PdfWriter()
    for i in range(max(0, offset - 1), min(offset + limit - 1, len(reader.pages))):
        writer.add_page(reader.pages[i])

    buffer = BytesIO()
    writer.write(buffer)
    return [
        {
            "type": "text",
            "text": (f"You have read pages {offset} to "
                     f"{min(offset + limit - 1, len(reader.pages))} of the PDF "
                     f"that has length {len(reader.pages)}."),
        },
        {
            "type": "file",
            "base64": base64.b64encode(buffer.getvalue()).decode(),
            "mime_type": "application/pdf",
            "filename": file_name,
        },
    ]


@tool
def write_extraction(content: str, runtime: ToolRuntime[ExtractorContext]):
    """Writes the extracted content to the runtime state."""
    return Command(update={
        "extraction": content,
        "messages": [ToolMessage("Extraction written to state.",
                                 tool_call_id=runtime.tool_call_id)],
    })


@tool
def read_extraction(runtime: ToolRuntime[ExtractorContext] = None):
    """Reads the extracted content from the runtime state."""
    return runtime.state.get("extraction", "No extraction content found in state.")


@tool
def append_extraction(content: str, runtime: ToolRuntime[ExtractorContext]):
    """Appends content to the existing extracted content in the runtime state."""
    extraction = runtime.state.get("extraction", "") + content
    return Command(update={
        "extraction": extraction,
        "messages": [ToolMessage("Content appended to extraction.",
                                 tool_call_id=runtime.tool_call_id)],
    })


class ExtractionEdit(BaseModel):
    content_to_edit: str
    new_content: str
    replace_all: bool = True


@tool
def edit_extraction(edits: list[ExtractionEdit], runtime: ToolRuntime[ExtractorContext]):
    """Edits multiple parts of the existing extracted content in the runtime state.

    Args:
        edits (list[ExtractionEdit]): List of replacement operations.
            - content_to_edit: text to find
            - new_content: replacement text
            - replace_all: replace all matches (default) or only first match
    """
    extraction = runtime.state.get("extraction", "")
    if not extraction:
        return "No extraction content found to edit."
    if not edits:
        return "No edits provided."

    updated = extraction
    total_replacements = 0
    missed = []

    for idx, edit in enumerate(edits, start=1):
        if not edit.content_to_edit:
            missed.append(idx)
            continue
        occurrences = updated.count(edit.content_to_edit)
        if occurrences == 0:
            missed.append(idx)
            continue
        if edit.replace_all:
            updated = updated.replace(edit.content_to_edit, edit.new_content)
            total_replacements += occurrences
        else:
            updated = updated.replace(edit.content_to_edit, edit.new_content, 1)
            total_replacements += 1

    if total_replacements == 0:
        return "No matching content found for any requested edit."

    message = f"Extraction edited successfully. Replacements applied: {total_replacements}."
    if missed:
        message += f" Edits not found: {missed}."

    return Command(update={
        "extraction": updated,
        "messages": [ToolMessage(message, tool_call_id=runtime.tool_call_id)],
    })


EXTRACTION_TOOLS = [read_pdf, write_extraction, read_extraction, append_extraction, edit_extraction]
