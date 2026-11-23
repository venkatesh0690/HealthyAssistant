"""Run python -m diary.jobs YYYY-MM-DD profiles.json daily, local household time."""
import json,sys
from server import database,initialize
from .engine import targets
from .service import analytics
def run(day,profiles):
    initialize()
    with database() as db:
        for person,p in profiles.items():
            alerts=analytics(db,person,day,targets(p)['goals'])['patterns']
            db.execute('INSERT OR REPLACE INTO diary_alert VALUES(?,?,?)',(person,day,json.dumps(alerts)))
if __name__=='__main__':
    if len(sys.argv) < 3:
        sys.exit("Usage: python -m diary.jobs YYYY-MM-DD profiles.json")
    try:
        with open(sys.argv[2], encoding='utf-8') as f:
            profiles = json.load(f)
        run(sys.argv[1], profiles)
    except FileNotFoundError:
        sys.exit(f"Error: Profile file '{sys.argv[2]}' not found.")
    except json.JSONDecodeError as e:
        sys.exit(f"Error: Invalid JSON in '{sys.argv[2]}': {e}")
