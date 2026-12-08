"""
Note operations for the OpenStreetMap API.
"""

from typing import Any, TYPE_CHECKING, cast
from xml.dom.minidom import Element

from . import dom, errors, parser

if TYPE_CHECKING:
    from .OsmApi import OsmApi


class NoteMixin:
    """Mixin providing note-related operations with pythonic method names."""

    def notes_get(
        self: "OsmApi",
        min_lon: float,
        min_lat: float,
        max_lon: float,
        max_lat: float,
        limit: int = 100,
        closed: int = 7,
    ) -> list[dict[str, Any]]:
        """
        Returns a list of dicts of notes in the specified bounding box.

        The limit parameter defines how many results should be returned.

        closed specifies the number of days a bug needs to be closed
        to no longer be returned.
        The value 0 means only open bugs are returned,
        -1 means all bugs are returned.

        All parameters are optional.
        """
        path = "/api/0.6/notes"
        params = {
            "bbox": f"{min_lon:f},{min_lat:f},{max_lon:f},{max_lat:f}",
            "limit": limit,
            "closed": closed,
        }
        data = self._session._get(path, params=params)
        return parser.parse_notes(data)

    def note_get(self: "OsmApi", note_id: int) -> dict[str, Any]:
        """
        Returns a note as dict.

        `note_id` is the unique identifier of the note.
        """
        uri = f"/api/0.6/notes/{note_id}"
        data = self._session._get(uri)
        note_element = cast(
            Element, dom.OsmResponseToDom(data, tag="note", single=True)
        )
        return dom.dom_parse_note(note_element)

    def note_create(self: "OsmApi", note_data: dict[str, Any]) -> dict[str, Any]:
        """
        Creates a note based on the supplied `note_data` dict:

            #!python
            {
                'lat': latitude of note,
                'lon': longitude of note,
                'text': text of the note,
            }

        Returns updated note data.
        """
        uri = "/api/0.6/notes"
        return self._note_action(uri, params=note_data)

    def note_comment(self: "OsmApi", note_id: int, comment: str) -> dict[str, Any]:
        """
        Adds a new comment to a note.

        Returns the updated note.
        """
        path = f"/api/0.6/notes/{note_id}/comment"
        return self._note_action(path, comment)

    def note_close(
        self: "OsmApi", note_id: int, comment: str | None = None
    ) -> dict[str, Any]:
        """
        Closes a note.

        Returns the updated note.

        If no session is provided to authenticate the request,
        `OsmApi.AuthenticationMissingError` is raised.
        """
        path = f"/api/0.6/notes/{note_id}/close"
        return self._note_action(path, comment, optional_auth=False)

    def note_reopen(
        self: "OsmApi", note_id: int, comment: str | None = None
    ) -> dict[str, Any]:
        """
        Reopens a note.

        Returns the updated note.

        If no session is provided to authenticate the request,
        `OsmApi.AuthenticationMissingError` is raised.

        If the requested element has been deleted,
        `OsmApi.ElementDeletedApiError` is raised.

        If the requested element can not be found,
        `OsmApi.ElementNotFoundApiError` is raised.
        """
        path = f"/api/0.6/notes/{note_id}/reopen"
        return self._note_action(path, comment, optional_auth=False)

    def notes_search(
        self: "OsmApi",
        query: str | None = None,
        limit: int = 100,
        closed: int = 7,
        min_lon: float | None = None,
        min_lat: float | None = None,
        max_lon: float | None = None,
        max_lat: float | None = None,
        userid: int | None = None,
        username: str | None = None,
        date_from: str | None = None,
        date_to: str | None = None,
        sort: str | None = None,
        order: str | None = None,
    ) -> list[dict[str, Any]]:
        """
        Returns a list of dicts of notes that match the given search criteria.

        `query` is a text to search for in the notes and their comments.
        It is optional, so you can e.g. search all notes of a user.

        The limit parameter defines how many results should be returned.

        closed specifies the number of days a bug needs to be closed
        to no longer be returned.
        The value 0 means only open bugs are returned,
        -1 means all bugs are returned.

        The bounding box is only applied if all four of `min_lon`,
        `min_lat`, `max_lon` and `max_lat` are given.

        `userid` or `username` restrict the search to notes that the given
        user has commented on. Unlike `changesets_get`, an unknown user is
        reported by the API as `OsmApi.ApiError` (HTTP 400).

        `date_from` and `date_to` restrict the search to a time range
        (`date_to` defaults to now on the API side). The range applies to
        the creation date, or to the last update date if
        `sort="updated_at"`.

        `sort` is either `"updated_at"` (default) or `"created_at"`.

        `order` is either `"newest"` (default, newest first) or `"oldest"`.

        If only some of the bounding box values are given,
        `ValueError` is raised.

        If `date_to` is given without `date_from`, if `sort` is neither
        `"updated_at"` nor `"created_at"`, or if `order` is neither
        `"newest"` nor `"oldest"`, `ValueError` is raised.
        """
        _validate_notes_search_args(date_from, date_to, sort, order)

        uri = "/api/0.6/notes/search"
        params: dict[str, Any] = {
            "limit": limit,
            "closed": closed,
        }
        if query is not None:
            params["q"] = query
        bbox = self._bbox_param(min_lon, min_lat, max_lon, max_lat)
        if bbox is not None:
            params["bbox"] = bbox
        if userid:
            params["user"] = userid
        if username:
            params["display_name"] = username
        if date_from:
            params["from"] = date_from
        if date_to:
            params["to"] = date_to
        if sort:
            params["sort"] = sort
        if order == "oldest":
            params["order"] = order
        data = self._session._get(uri, params=params)
        return parser.parse_notes(data)

    def _note_action(
        self: "OsmApi",
        path: str,
        comment: str | None = None,
        optional_auth: bool = True,
        params: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Performs an action on a Note with a comment

        Return the updated note
        """
        uri = path
        final_params = params.copy() if params else {}
        if comment is not None:
            final_params["text"] = comment
        try:
            result = self._session._post(
                uri,
                None,
                optionalAuth=optional_auth,
                params=final_params if final_params else None,
            )
        except errors.ApiError as e:
            if e.status == 409:
                raise errors.NoteAlreadyClosedApiError(
                    e.status, e.reason, e.payload
                ) from e
            else:
                raise

        # parse the result
        note_element = cast(
            Element, dom.OsmResponseToDom(result, tag="note", single=True)
        )
        return dom.dom_parse_note(note_element)


def _validate_notes_search_args(
    date_from: str | None,
    date_to: str | None,
    sort: str | None,
    order: str | None,
) -> None:
    if date_to and not date_from:
        raise ValueError("date_to requires date_from")
    if sort not in (None, "updated_at", "created_at"):
        raise ValueError(f"sort must be 'updated_at' or 'created_at', got {sort!r}")
    if order not in (None, "newest", "oldest"):
        raise ValueError(f"order must be 'newest' or 'oldest', got {order!r}")
