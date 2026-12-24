# SmartStock — PostgreSQL edition

## 1. Configure PostgreSQL
PostgreSQL Server must be running locally (default port 5432).
Open `.env` and replace `CHANGE_ME` with the password you set for the PostgreSQL
superuser `postgres`. Do not share this password.

The application uses:
- PostgreSQL as the default database (`postgresql+psycopg`)
- Flask + Flask-SQLAlchemy for the backend
- HTML/Jinja2, CSS and JavaScript for the frontend

## 2. First launch
Double-click `start_smartstock.bat`. It creates a Python virtual environment
if needed, installs dependencies and starts the app.
Open http://127.0.0.1:5000

On the first launch, the application creates its tables in PostgreSQL and adds
demo categories/products if the database is empty.

## 3. Preserve existing SQLite data
The archive contains the previous SQLite database at `database/smartstock.db`.
It is kept as a backup and is not deleted or overwritten.

After editing `.env`, you can migrate its categories, products, operations and
settings into an EMPTY PostgreSQL database by opening PowerShell in this folder
and running:

    py -m venv venv
    .\venv\Scripts\activate
    pip install -r requirements.txt
    python migrate_sqlite_to_postgres.py

The migration script refuses to run if PostgreSQL already contains rows, to
avoid duplicates. It does not modify the SQLite source file. Run migration
before the first normal app launch (or after clearing only the target DB).

## 4. Verify PostgreSQL
In SQL Shell (psql), connect to `smartstock`, then run:

    \dt
    SELECT COUNT(*) FROM products;
    SELECT COUNT(*) FROM operations;

## 5. Notes
- Keep `.env` private; it contains your local database password.
- The app listens on port 5000 and binds to 0.0.0.0 for local-network demo access.
- For a demo on this PC, use http://127.0.0.1:5000.

## Перед первым запуском

1. Откройте `.env` и замените `YOUR_NEW_PASSWORD` на пароль пользователя PostgreSQL `postgres`.
2. Если в пароле есть специальные символы (`@`, `:`, `/`, `#`, `%`), используйте URL-кодирование.
3. Убедитесь, что служба PostgreSQL запущена и база `smartstock` создана.
4. Запустите `start_smartstock.bat`. При первом запуске BAT создаст виртуальное окружение и установит зависимости.
5. Откройте `http://127.0.0.1:5000`.

В левом нижнем углу интерфейса отображается фактически используемая СУБД: PostgreSQL или SQLite.

