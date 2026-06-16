from flask import Flask, make_response
from flask import request
from flask import render_template
import requests
import datetime
from datetime import timedelta
from icalendar import Calendar, Event, Timezone
from pytz import UTC
from flask_bootstrap import Bootstrap
from dateutil import parser

from objects import Activity


_BASE_URL = "https://birminghamleisure.legendonlineservices.co.uk/birmingham_comm_rg_home"
_TIMEOUT = 10
_session = requests.Session()
locationscache = {}


def default_arg(arg, default):
    if arg and arg[0] != '':
        return int(arg[0])
    return default


def get_events(facility, activity, days=30):
    days = min(max(int(days), 1), 90)
    url = f"{_BASE_URL}/Timetable/GetClassTimeTable"
    payload = {
        'ResourceSubTypeIdList': activity,
        'FacilityLocationIdList': facility,
        'DateFrom': datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0).astimezone().isoformat(),
        'DateTo': (datetime.datetime.now().replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=days + 1)).astimezone().isoformat(),
    }
    response = _session.post(url, json=payload, timeout=_TIMEOUT)
    response.raise_for_status()
    return [
        Activity(a['title'], a['start'], a['end'], a['FacilityName'], facility, a['AvailableSlots'], a['Capacity'])
        for a in response.json()['Results']
    ]


def get_locations():
    url = f"{_BASE_URL}/filteredlocationhierarchy"
    response = _session.get(url, timeout=_TIMEOUT)
    response.raise_for_status()
    return response.json()


def get_location_name(id):
    global locationscache
    id = int(id)
    if id in locationscache:
        return locationscache[id]
    raw = get_locations()
    locations = {}
    for r in raw:
        group = r['Name']
        for c in r.get('Children', []):
            locations[c['Id']] = {"name": c['Name'], "group": group}
    locationscache = locations
    return locations[id]


def clean_location(location, facility):
    return location.replace(f"{facility} - ", "")


def create_app():
    app = Flask("app")
    Bootstrap(app)
    return app


app = create_app()


@app.template_filter()
def format_datetime(value, format='medium'):
    return parser.parse(value).strftime("%a %-d %b %-H:%M")


@app.template_filter()
def name_cleaner(value):
    return value.replace("_", " ").replace(" RG", "")


@app.route("/")
def index():
    return render_template('home.html', sites=get_locations())


@app.route('/facility/<int:id>')
def facility(id):
    url = f"{_BASE_URL}/Bookings/ActivitySubTypes?LocationIds={id}&ReturnAll=true&ResourceSubTypeCategoryId="
    response = _session.get(url, timeout=_TIMEOUT)
    response.raise_for_status()
    return render_template('facility.html', data=response.json(), facility=id, facilityname=get_location_name(id))


@app.route('/facility/<int:id>/events')
def events(id):
    activities = request.args.getlist('activity')
    days = default_arg(request.args.getlist('days'), 14)
    results = get_events(id, activities, days)
    return render_template('events.html', data=results, facility=id, activity=activities, days=days, facilityname=get_location_name(id))


@app.route('/facility/<int:id>/events.ics')
def events_ical(id):
    activities = request.args.getlist('activity')
    days = default_arg(request.args.getlist('days'), 30)

    cal = Calendar()
    cal.add("prodid", "-//leisurecalendar//")
    cal.add("version", "2.0")

    timezone = Timezone()
    timezone.add('TZID', 'Europe/London')
    cal.add_component(timezone)

    for a in get_events(id, activities, days):
        loc = get_location_name(a.location)
        event = Event()
        event.add("summary", a.title)
        event.add("dtstart", a.start)
        event.add("dtend", a.end)
        event.add("dtstamp", datetime.datetime.now(tz=UTC))
        event.add("priority", 5)
        event.add("description", f"{a.available}/{a.capacity}\n{clean_location(a.facility, loc['name'])}")
        event.add("LOCATION", loc['name'])
        cal.add_component(event)

    response = make_response(cal.to_ical())
    response.headers['Content-Type'] = 'text/calendar; charset=utf-8'
    if not app.debug:
        response.headers['Content-Disposition'] = "attachment; filename=activities.ics"
    return response
