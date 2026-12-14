from pathlib import Path
from yandex_music import Client

TOKEN_FILE = Path(__file__).parent / "yandex_token.txt"

def authorize():
    print("Подключение Яндекс Музыки ...")
    client = Client()
    
    def show_code(code):
        print("\nДля авторизации открой ссылку:")
        print(code.verification_url)
        
        print("\nТвой код")
        print(code.user_code)
        print(f"\nКод действителен {code.expires_in}")
    try:
        token = client.device_auth(on_code=show_code)
        
        TOKEN_FILE.write_text(
            token.access_token,
            encoding="utf-8"
        )
        
        client.init()
        login = client.me.account.login
        print("\nАвторизация успешна!")
        print(f"Аккаунт: {login}")
        print("Токен сохранен локально")
        
    except Exception as error:
            print(f"\n Ошибка авторизации: {error}")

if __name__ == "__main__":
    authorize()