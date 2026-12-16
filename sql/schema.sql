PRAGMA foreign_keys = ON;

CREATE TABLE cinema(id TEXT PRIMARY KEY, name TEXT NOT NULL) STRICT;
CREATE TABLE hall(
    id TEXT PRIMARY KEY, cinema TEXT NOT NULL REFERENCES cinema(id),
    capacity INTEGER NOT NULL CHECK(capacity > 0),
    stereo INTEGER NOT NULL CHECK(stereo IN (0,1))
) STRICT;
CREATE TABLE film(
    id TEXT PRIMARY KEY, title TEXT NOT NULL,
    duration INTEGER NOT NULL CHECK(duration BETWEEN 1 AND 1440),
    format TEXT NOT NULL CHECK(format IN ('2D','3D'))
) STRICT;
CREATE TABLE request(
    id TEXT PRIMARY KEY, cinema TEXT NOT NULL REFERENCES cinema(id),
    film TEXT NOT NULL REFERENCES film(id), day TEXT NOT NULL,
    start INTEGER NOT NULL CHECK(start BETWEEN 0 AND 1439),
    demand INTEGER NOT NULL CHECK(demand > 0),
    priority INTEGER UNIQUE NOT NULL
) STRICT;
CREATE TABLE decision(
    engine TEXT NOT NULL CHECK(engine IN ('python','java')),
    request TEXT NOT NULL REFERENCES request(id),
    status TEXT NOT NULL CHECK(status IN ('OK','HOURS','BUSY','UNSUITABLE')),
    hall TEXT REFERENCES hall(id), finish INTEGER, free INTEGER,
    PRIMARY KEY(engine,request),
    CHECK((status='OK' AND hall IS NOT NULL AND finish IS NOT NULL AND free IS NOT NULL)
       OR (status<>'OK' AND hall IS NULL AND finish IS NULL AND free IS NULL))
) STRICT;
CREATE INDEX by_hall ON decision(engine,hall,free);
CREATE VIEW schedule AS
 SELECT d.engine,r.id,r.day,r.start,d.finish,d.free,d.hall,f.title,r.demand,h.capacity
 FROM decision d JOIN request r ON d.request=r.id
 JOIN hall h ON d.hall=h.id JOIN film f ON f.id=r.film
 WHERE d.status='OK';

CREATE TRIGGER validate_slot BEFORE INSERT ON decision WHEN NEW.status='OK'
BEGIN
    SELECT RAISE(ABORT,'invalid screening') WHERE NOT EXISTS(
        SELECT 1 FROM request r JOIN film f ON r.film=f.id
        JOIN hall h ON h.cinema=r.cinema
        WHERE r.id=NEW.request AND h.id=NEW.hall AND h.capacity>=r.demand
          AND (f.format='2D' OR h.stereo=1)
          AND r.start>=480 AND NEW.finish=r.start+f.duration
          AND NEW.free=NEW.finish+15 AND NEW.free<=1380);
    SELECT RAISE(ABORT,'overlap') WHERE EXISTS(
        SELECT 1 FROM schedule s JOIN request r ON r.id=NEW.request
        WHERE s.engine=NEW.engine AND s.hall=NEW.hall AND s.day=r.day
          AND s.start<NEW.free AND r.start<s.free);
END;
CREATE TRIGGER freeze_decision BEFORE UPDATE ON decision
BEGIN
    SELECT RAISE(ABORT,'recalculate instead of editing');
END;
