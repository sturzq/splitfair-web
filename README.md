# splitfair web

A small web app for splitting shared expenses in a group, built with Flask and
SQLite. It is the web version of my command-line tool, splitfair.

![A group page showing balances and suggested payments](docs/screenshot.png)

## Features

- Groups, people and expenses shared by any subset of the group
- Balances and suggested payments, with a "Mark paid" button
- CSV export and a JSON API
- Money stored as whole cents
- CSRF protection, parameterised SQL and escaped output
- Automated tests, run by GitHub Actions

## Run it

Requires Python 3.9 or newer.

```bash
python -m pip install -r requirements.txt
python -m flask --app app run
```

Open http://127.0.0.1:5000. Data is saved in `instance/splitfair.db`.

## API

`GET /api/groups/<id>`

```json
{
  "name": "Trip",
  "balances": {"Ana": "25.00", "Radu": "-25.00"},
  "payments": [{"from": "Radu", "to": "Ana", "amount": "25.00"}]
}
```

## Tests

```bash
python -m unittest discover -s tests -t .
```

## Project layout

| Path | Contents |
| --- | --- |
| `app/__init__.py` | Routes |
| `app/db.py` | Database tables and queries |
| `app/money.py` | Splitting and settling |
| `app/templates/` | HTML pages |
| `tests/` | Tests |

## Limitations

There are no user accounts, so anyone who can reach the server can read and
change everything. Run it on your own computer, not on the public internet.

## License

[MIT](LICENSE)
