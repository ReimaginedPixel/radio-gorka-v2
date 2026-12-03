import os

from ytmusicapi import YTMusic

_client = None
_public_client = None


def client():
    """YTMusic zalogowany z browser.json, tylko do akcji DJ-ów (playlista, historia).

    Tworzony przy pierwszym użyciu, żeby backend startował bez browser.json.
    """
    global _client
    if _client is None:
        _client = YTMusic(os.getenv("yt_auth_file", "browser.json"))
    return _client


def public_client():
    """YTMusic bez logowania do wyszukiwania i sprawdzania utworów.

    Te zapytania może wywołać każdy anonimowy gość, więc nie idą przez konto z browser.json:
    zalew zapytań mógłby zablokować to konto (CAPTCHA, limit) i zepsuć playlistę radia.
    """
    global _public_client
    if _public_client is None:
        _public_client = YTMusic()
    return _public_client


def remove_from_playlist(playlist_id, video_id):
    """Usuwa wszystkie wystąpienia utworu z playlisty. Zwraca False, jeśli go tam nie było."""
    playlist = client().get_playlist(playlist_id, limit=None)
    tracks = [
        {"videoId": t["videoId"], "setVideoId": t["setVideoId"]}
        for t in playlist.get("tracks", [])
        if t.get("videoId") == video_id and t.get("setVideoId")
    ]
    if not tracks:
        return False
    client().remove_playlist_items(playlist_id, tracks)
    return True
