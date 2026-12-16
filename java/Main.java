import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

// Only validated files from run.py are accepted by the adapter.
public final class Main {
    record Film(int duration, String format) {}
    record Request(String id, String cinema, String day, int start, int demand, Film film) {}
    record Slot(int start, int free) {
        boolean overlaps(Slot other) {
            return start < other.free && other.start < free;
        }
    }

    static class Hall {
        final String id;
        final String cinema;
        final int capacity;
        private final Map<String, List<Slot>> schedule = new HashMap<>();

        Hall(String id, String cinema, int capacity) {
            this.id = id;
            this.cinema = cinema;
            this.capacity = capacity;
        }

        boolean supports(String format) {
            return "2D".equals(format);
        }

        boolean fits(Request request) {
            return cinema.equals(request.cinema) && capacity >= request.demand
                    && supports(request.film.format);
        }

        boolean available(String day, Slot slot) {
            return schedule.getOrDefault(day, List.of()).stream().noneMatch(slot::overlaps);
        }

        void reserve(String day, Slot slot) {
            schedule.computeIfAbsent(day, k -> new ArrayList<>()).add(slot);
        }
    }

    static final class StereoHall extends Hall {
        StereoHall(String id, String cinema, int capacity) {
            super(id, cinema, capacity);
        }

        @Override
        boolean supports(String format) {
            return super.supports(format) || "3D".equals(format);
        }
    }

    interface HallPolicy {
        boolean prefer(Hall candidate, Hall current);
    }

    static final class BestFit implements HallPolicy {
        private static final Comparator<Hall> ORDER =
                Comparator.comparingInt((Hall h) -> h.capacity).thenComparing(h -> h.id);

        public boolean prefer(Hall candidate, Hall current) {
            return current == null || ORDER.compare(candidate, current) < 0;
        }
    }

    static final class Planner {
        static final int OPEN = 480, CLOSE = 1380, CLEANUP = 15;
        private final List<Hall> halls;
        private final HallPolicy policy;

        Planner(List<Hall> halls, HallPolicy policy) {
            this.halls = halls;
            this.policy = policy;
        }

        String assign(Request request) {
            int end = request.start + request.film.duration;
            Slot slot = new Slot(request.start, end + CLEANUP);
            if (request.start < OPEN || slot.free > CLOSE) {
                return request.id + ",HOURS,,,";
            }
            Hall best = null;
            boolean suitable = false;
            for (Hall hall : halls) {
                if (!hall.fits(request)) continue;
                suitable = true;
                if (hall.available(request.day, slot) && policy.prefer(hall, best)) {
                    best = hall;
                }
            }
            if (best == null) {
                return request.id + (suitable ? ",BUSY,,," : ",UNSUITABLE,,,");
            }
            best.reserve(request.day, slot);
            return request.id + ",OK," + best.id + "," + end + "," + slot.free;
        }
    }

    static List<String[]> rows(Path folder, String name) throws IOException {
        return Files.readAllLines(folder.resolve(name + ".csv")).stream().skip(1)
                .map(line -> line.split(",", -1)).collect(Collectors.toList());
    }

    public static void main(String[] args) throws IOException {
        Path input = Path.of(args[0]);
        List<Hall> halls = new ArrayList<>();
        for (String[] row : rows(input, "halls")) {
            int capacity = Integer.parseInt(row[2]);
            halls.add("1".equals(row[3]) ? new StereoHall(row[0], row[1], capacity)
                    : new Hall(row[0], row[1], capacity));
        }
        Map<String, Film> films = new HashMap<>();
        for (String[] row : rows(input, "films")) {
            films.put(row[0], new Film(Integer.parseInt(row[2]), row[3]));
        }
        Planner planner = new Planner(halls, new BestFit());
        StringBuilder out = new StringBuilder("request,status,hall,end,free\n");
        for (String[] row : rows(input, "requests")) {
            Request request = new Request(row[0], row[1], row[3], Integer.parseInt(row[4]),
                    Integer.parseInt(row[5]), films.get(row[2]));
            out.append(planner.assign(request)).append('\n');
        }
        Files.writeString(Path.of(args[1]), out);
    }
}
