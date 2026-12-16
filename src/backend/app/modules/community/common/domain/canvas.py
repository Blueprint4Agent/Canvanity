from app.common.domain.community.canvas import CanvasMetadata, CanvasPublicationInfo, as_utc
from app.common.domain.community.tag import TagResponse

from .entity import Canvas, CanvasPublication


def metadata(canvas: Canvas, tags: list[TagResponse]) -> CanvasMetadata:
    return CanvasMetadata(
        id=canvas.id,
        board_id=canvas.board_id,
        shelf_id=canvas.shelf_id,
        author_id=canvas.author_id,
        title=canvas.title,
        summary=canvas.summary,
        visibility=canvas.visibility,
        status=canvas.status,
        revision=canvas.revision,
        trashed_at=as_utc(canvas.trashed_at) if canvas.trashed_at else None,
        created_at=as_utc(canvas.created_at),
        updated_at=as_utc(canvas.updated_at),
        tags=tags,
    )


def publication_info(publication: CanvasPublication) -> CanvasPublicationInfo:
    return CanvasPublicationInfo(
        publication_revision=publication.publication_revision,
        source_metadata_revision=publication.source_metadata_revision,
        source_document_revision=publication.source_document_revision,
        published_at=as_utc(publication.published_at),
    )
