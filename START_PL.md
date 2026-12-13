# Echo · pierwszy start na Windows 11

1. Rozpakuj ZIP do nowego folderu. Otwórz w VS Code katalog z plikiem start_windows.bat. Wybierz Terminal → New Terminal.
2. W PowerShell sprawdź wersję przez `py -3 --version`. Zalecany jest Python 3.12–3.14 x64.
3. Uruchom `.\start_windows.bat`. Pierwszy start wymaga internetu. Instalator pobierze biblioteki i około 60 MB modelu Whisper. Jeśli chcesz tylko tekst, użyj `.\start_windows.bat text`.
4. Echo 1.1 otworzy nową kartę na wolnym porcie. Jeżeli karta nie pojawi się automatycznie, skopiuj adres z wiersza „Echo 1.1 | http://127.0.0.1:…” do nowej karty. Nie korzystaj ze starej zakładki na porcie 8011. Zostaw terminal otwarty. Ctrl+C zatrzyma serwer.
5. Kliknij mikrofon, zezwól na dostęp i powiedz „Przygotuj raport z dzisiejszych transakcji”. Kliknij ponownie, by zakończyć. Limit wynosi 15 sekund. Sprawdź tekst, także słowo „nie”. Whisper potrafi pomijać lub dodawać słowa. W razie pomyłki popraw tekst ręcznie.
6. Kliknij **Pokaż plan**. Sprawdź nazwę pliku oraz datę i wybierz **Zatwierdź i wykonaj** lub **Anuluj**. Po dwóch minutach trzeba utworzyć nowy plan. Wynik można pobrać w formacie TXT.

## Demo do pokazania rekruterowi

Na pierwszym uruchomieniu aplikacja tworzy lokalnie trzy przykłady w katalogu demo. W dniu utworzenia pliku raport dzienny powinien pokazać pięć transakcji. Dwie rozliczone transakcje EUR sumują się do 1200,00. W USD jedna transakcja ma status FAILED i kwotę 890,00. Następnego dnia przykładowy raport dzienny będzie pusty. Aby otrzymać świeże próbki, zatrzymaj serwer i zmień nazwę folderu demo na inną, np. demo-archiwum. Po restarcie powstanie nowy zestaw.

- „Znajdź ostatni raport” podaje ścieżkę najnowszego pliku z nazwą zawierającą raport lub report.
- „Przeanalizuj arkusz Excel” sprawdza pierwszą kartę XLSX. Zlicza kolumny, wiersze, braki i formuły. Formuł nie uruchamia.
- „Podsumuj dokument PDF” pokazuje pierwsze zdania oraz wyciąg z maksymalnie pięciu stron, bez OCR. Skrót zachowuje język dokumentu. Opcjonalna Ollama może przygotować streszczenie po polsku.
- „Otwórz Visual Studio Code” działa ze standardową instalacją Code.exe dla użytkownika lub systemu. Otwiera nowe okno bez rozszerzeń. Nie uruchamia innych programów.
- „Przygotuj raport z dzisiejszych transakcji” korzysta z daty komputera w momencie planowania. CSV musi mieć układ jak w demo.

## Własne pliki

Przygotuj osobny folder z kopiami zaufanych, fikcyjnych danych. Zatrzymaj serwer. W tym samym oknie PowerShell ustaw ścieżkę do istniejącego folderu, a potem uruchom program.

```powershell
$env:ECHO_FOLDER = "$HOME\Documents\EchoTest"
.\start_windows.bat
```

Program pokazuje tylko pliki bezpośrednio w tym folderze, do 5 MB każdy. Jeśli pasuje kilka, wybierz plik z listy. Zmiana folderu wymaga restartu. Powrót do demo po zatrzymaniu programu:

```powershell
Remove-Item Env:ECHO_FOLDER -ErrorAction SilentlyContinue
.\start_windows.bat
```

Przy lokalnie działającej Ollamie opcjonalnie ustaw przed startem `$env:ECHO_MODEL = "nazwa-zainstalowanego-modelu"`. Wybierz model działający lokalnie. Tylko zaznaczenie pola dla PDF i zatwierdzenie planu przesyła wyciąg do tej usługi. Wynik modelu zawsze porównaj ze źródłem.

## Jeśli coś nie działa

- Sprawdź przez `dir`, czy terminal widzi start_windows.bat. Nie otwieraj podfolderu voice jako katalogu głównego.
- Gdy mikrofon jest niedostępny, sprawdź uprawnienia witryny oraz ustawienia prywatności mikrofonu Windows. Odśwież stronę po restarcie. Działa też wpisywanie z klawiatury.
- Gdy pobieranie modelu się nie powiedzie, skrypt przejdzie do trybu tekstowego. Spróbuj ponownie po sprawdzeniu dostępu do Hugging Face.
- Testy po pełnej instalacji uruchom w nowym terminalu przez `.\.venv\Scripts\python.exe -m unittest discover -v`.

## Ćwiczenie z Pythona

W voice/agent.py znajdź COMMANDS i regułę latest. Dodaj do grupy (znajdz|pokaz) słowo wyszukaj. W tests/test_echo.py dopisz w test_examples linię `self.assertEqual(agent.intent("Wyszukaj ostatni raport"), "latest")` na poziomie pętli for, poza jej wnętrzem. Uruchom testy i zrestartuj aplikację. Nowa fraza powinna prowadzić do tego samego planu.
