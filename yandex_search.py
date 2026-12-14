from pathlib import Path
from yandex_music import Client

TOKEN_FILE = Path(__file__).parent / "yandex_token.txt"

def get_client():
    if not TOKEN_FILE.exists():
        raise FileNotFoundError("Файл токена не найден")
        
    token = TOKEN_FILE.read_text(encoding="utf-8").strip()
    if not token:
        raise ValueError("Файл токена пустой")
    return Client(token).init()
    
def search_music(query):
    client = get_client()
    result = client.search(query, type_="track")
    
    if not result or not result.tracks:
        print("не найдено")
        return None
    tracks = result.tracks.results
    
    if not tracks:
        print("Ничего не найднено")
        return None
    track = tracks[0]
    
    artists = ", ".join(
        artist.name for artist in track.artists
    )
    
    print(f"ДЖарвис нашел: {track.title} - {artists}")
    return track
