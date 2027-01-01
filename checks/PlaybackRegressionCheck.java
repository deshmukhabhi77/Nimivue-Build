import eu.kanade.tachiyomi.ui.player.PlaybackBufferState;
import eu.kanade.tachiyomi.ui.player.PlaybackNativeQueue;
import static eu.kanade.tachiyomi.ui.player.PlaybackBufferState.Event.*;

import com.sun.net.httpserver.HttpServer;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.net.HttpURLConnection;
import java.net.URL;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

/**
 * Host-side regression checks for the actual Phase 3 queue and reducer.
 * The HTTP test deliberately blocks a Java I/O operation, not MPV/JNI or Android.
 */
public final class PlaybackRegressionCheck {
    private static final int WAIT = 10;
    private static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }
    private static void await(CountDownLatch latch, String label) throws InterruptedException {
        check(latch.await(WAIT, TimeUnit.SECONDS), label + " timed out");
    }
    private static void waitUnchecked(CountDownLatch latch) {
        try { await(latch, "worker gate"); }
        catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new AssertionError(e); }
    }
    private static PlaybackNativeQueue open() throws InterruptedException {
        long until = System.nanoTime() + TimeUnit.SECONDS.toNanos(WAIT);
        do {
            PlaybackNativeQueue lane = PlaybackNativeQueue.tryOpen();
            if (lane != null) return lane;
            Thread.sleep(1);
        } while (System.nanoTime() < until);
        throw new AssertionError("native lane was not released");
    }
    private static PlaybackBufferState ready() {
        return PlaybackBufferState.initial().apply(SUBMIT).apply(START).apply(LOADED);
    }
    private static void bufferStress() {
        Random random = new Random(2019);
        PlaybackBufferState state = ready();
        for (int cycle = 0; cycle < 10000; cycle++) {
            if (random.nextBoolean()) {
                state = state.apply(CACHE_WAIT).apply(SEEK);
            } else {
                state = state.apply(SEEK).apply(CACHE_WAIT);
            }
            check(state.isLoading(), "concurrent waits " + cycle);
            if (random.nextBoolean()) {
                state = state.apply(RESTART).apply(SEEK_READY);
                check(state.isLoading(), "restart must not hide cache wait " + cycle);
                state = state.apply(CACHE_READY);
            } else {
                state = state.apply(CACHE_READY).apply(CACHE_READY);
                check(state.isLoading(), "cache-ready must not hide seek " + cycle);
                state = state.apply(random.nextBoolean() ? RESTART : SEEK_READY);
            }
            check(!state.isLoading(), "recovery " + cycle);
            // Quality or episode switch while starved; old terminal/progress signals are
            // ignored during resolution and queued load, before a new START.
            if (cycle % 5 == 0) {
                state = state.apply(CACHE_WAIT).apply(REQUEST);
                check(state.apply(END).apply(LOADED).apply(CACHE_READY).isLoading(), "old file during resolution");
                state = state.apply(SUBMIT);
                check(state.apply(END).apply(SEEK_READY).isLoading(), "old file while queued");
                state = state.apply(START).apply(LOADED);
                check(!state.isLoading(), "replacement starts without stale flags");
            }
            if (cycle % 7 == 0) {
                state = state.apply(CACHE_WAIT).apply(SEEK).apply(random.nextBoolean() ? END : FAILED);
                check(!state.isLoading(), "terminal event must clear waits");
                check(state.apply(CACHE_WAIT).apply(SEEK).apply(LOADED).apply(RESTART) == state,
                        "terminal state must ignore late events");
                state = state.apply(REQUEST).apply(SUBMIT).apply(START).apply(LOADED);
                check(!state.isLoading(), "manual retry");
            }
        }
        System.out.println("PASS 10000 cache/seek recovery cycles, including quality replacement and terminal retry");
    }

    /** 6-second real HTTP wait, with a separately scheduled UI proxy. No public network. */
    private static void delayedHttpRecovery() throws Exception {
        PlaybackNativeQueue lane = open();
        CountDownLatch request = new CountDownLatch(1), serverRelease = new CountDownLatch(1);
        CountDownLatch finished = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();
        AtomicLong elapsed = new AtomicLong();
        HttpServer server = HttpServer.create(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), 0), 0);
        server.createContext("/stall", exchange -> {
            try {
                byte[] data = {42};
                exchange.sendResponseHeaders(200, data.length);
                request.countDown();
                waitUnchecked(serverRelease);
                exchange.getResponseBody().write(data);
            } finally {
                exchange.close();
            }
        });
        server.start();
        ScheduledExecutorService timer = Executors.newSingleThreadScheduledExecutor();
        ExecutorService ui = Executors.newSingleThreadExecutor();
        AtomicBoolean closed = new AtomicBoolean(false);
        try {
            int port = server.getAddress().getPort();
            check(lane.submit(() -> {
                long start = System.nanoTime();
                HttpURLConnection connection = null;
                try {
                    connection = (HttpURLConnection) new URL("http://127.0.0.1:" + port + "/stall").openConnection();
                    connection.setConnectTimeout(3000);
                    connection.setReadTimeout(12000);
                    try (java.io.InputStream input = connection.getInputStream()) {
                        check(input.read() == 42, "local delayed HTTP payload");
                    }
                } catch (Throwable t) {
                    failure.set(t);
                } finally {
                    if (connection != null) connection.disconnect();
                    elapsed.set(TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start));
                    finished.countDown();
                }
            }), "queue HTTP test");
            await(request, "HTTP server received request");
            timer.schedule(serverRelease::countDown, 6, TimeUnit.SECONDS);
            AtomicInteger absoluteExecuted = new AtomicInteger();
            AtomicInteger barrierExecuted = new AtomicInteger();
            long startUi = System.nanoTime();
            Future<?> uiTasks = ui.submit(() -> {
                PlaybackBufferState state = ready().apply(CACHE_WAIT);
                for (int i = 1; i <= 2000; i++) {
                    final int value = i;
                    check(lane.submitLatest("absolute-seek", () -> absoluteExecuted.set(value)),
                            "repeated seek rejected unexpectedly");
                }
                check(lane.submit(barrierExecuted::incrementAndGet), "ordering barrier accepted");
                state = state.apply(SEEK).apply(RESTART);
                check(state.isLoading(), "network still waiting despite restart event");
            });
            uiTasks.get(2, TimeUnit.SECONDS);
            long uiMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - startUi);
            check(finished.getCount() == 1, "proxy returned before delayed I/O completes");
            check(absoluteExecuted.get() == 0 && barrierExecuted.get() == 0, "native work remains serialized");
            CountDownLatch drained = new CountDownLatch(1);
            check(lane.submit(drained::countDown), "drain marker");
            await(finished, "HTTP read recovered");
            await(drained, "queued commands after HTTP");
            check(failure.get() == null, "HTTP operation failed: " + failure.get());
            check(elapsed.get() >= 5000, "HTTP stall too short: " + elapsed.get());
            check(absoluteExecuted.get() == 2000 && barrierExecuted.get() == 1, "latest seek and barrier applied");
            CountDownLatch destroyed = new CountDownLatch(1);
            lane.close(destroyed::countDown);
            closed.set(true);
            await(destroyed, "HTTP test teardown");
            System.out.printf("PASS real loopback HTTP stall %dms; 2000 queued seek submissions and state checks %dms%n",
                    elapsed.get(), uiMs);
        } finally {
            serverRelease.countDown();
            server.stop(0);
            timer.shutdownNow();
            ui.shutdownNow();
            if (!closed.get()) lane.close(() -> {});
        }
    }

    private static void saturationAndConcurrentProducers() throws Exception {
        PlaybackNativeQueue lane = open();
        CountDownLatch active = new CountDownLatch(1), release = new CountDownLatch(1);
        check(lane.submit(() -> { active.countDown(); waitUnchecked(release); }), "blocking native operation");
        await(active, "native entered");
        ExecutorService producers = Executors.newFixedThreadPool(4);
        Set<Integer> accepted = ConcurrentHashMap.newKeySet();
        List<Integer> executed = Collections.synchronizedList(new ArrayList<>());
        List<Future<?>> work = new ArrayList<>();
        try {
            for (int producer = 0; producer < 4; producer++) {
                final int id = producer;
                work.add(producers.submit(() -> {
                    for (int n = 0; n < 1000; n++) {
                        final int value = id * 1000 + n;
                        if (lane.submit(() -> executed.add(value))) accepted.add(value);
                    }
                }));
            }
            for (Future<?> task : work) task.get(WAIT, TimeUnit.SECONDS);
            check(accepted.size() == 64, "bounded queue expected 64; got " + accepted.size());
            check(executed.isEmpty(), "blocked native operation not bypassed");
        } finally {
            producers.shutdownNow();
            release.countDown();
        }
        long until = System.nanoTime() + TimeUnit.SECONDS.toNanos(WAIT);
        while (executed.size() < accepted.size() && System.nanoTime() < until) Thread.sleep(1);
        check(executed.size() == 64 && new HashSet<>(executed).equals(accepted), "loss or duplicate under contention");
        int[] previous = {-1, 999, 1999, 2999};
        synchronized (executed) {
            for (int value : executed) {
                int producer = value / 1000;
                check(value > previous[producer], "per-producer FIFO violated");
                previous[producer] = value;
            }
        }
        CountDownLatch destroyed = new CountDownLatch(1);
        lane.close(destroyed::countDown);
        await(destroyed, "contention teardown");
        System.out.println("PASS 4000 concurrent submissions; exactly 64 accepted, executed once in producer order");
    }

    private static void fullQueueReplacement() throws Exception {
        PlaybackNativeQueue lane = open();
        CountDownLatch active = new CountDownLatch(1), unblock = new CountDownLatch(1), applied = new CountDownLatch(1);
        AtomicInteger ordinary = new AtomicInteger(), latest = new AtomicInteger();
        try {
            check(lane.submit(() -> { active.countDown(); waitUnchecked(unblock); }), "block");
            await(active, "full queue native entry");
            for (int i = 0; i < 63; i++) check(lane.submit(ordinary::incrementAndGet), "ordinary pending command");
            check(lane.submitLatest("absolute-seek", () -> latest.set(-1)), "64th command");
            check(!lane.submitLatest("speed", () -> latest.set(-2)), "different key cannot bypass full queue");
            for (int i = 1; i <= 1000; i++) {
                final int value = i;
                check(lane.submitLatest("absolute-seek", () -> { latest.set(value); if (value == 1000) applied.countDown(); }),
                        "same-key replacement should fit full queue");
            }
            unblock.countDown();
            await(applied, "latest full-queue seek");
            check(ordinary.get() == 63 && latest.get() == 1000, "full queue barriers and latest seek");
        } finally {
            unblock.countDown();
            lane.close(() -> {});
        }
        System.out.println("PASS full queue latest-seek replacement preserves 63 ordinary commands");
    }

    private static void repeatedLifecycleExit() throws Exception {
        ExecutorService caller = Executors.newSingleThreadExecutor();
        try {
            for (int cycle = 0; cycle < 50; cycle++) {
                PlaybackNativeQueue lane = open();
                CountDownLatch active = new CountDownLatch(1), release = new CountDownLatch(1), destroyed = new CountDownLatch(1);
                CountDownLatch pause = new CountDownLatch(1);
                AtomicInteger forbidden = new AtomicInteger();
                List<FutureTask<Integer>> pending = new ArrayList<>();
                try {
                    check(lane.submit(() -> { active.countDown(); waitUnchecked(release); }), "in-flight native task");
                    await(active, "exit native entry");
                    for (int i = 0; i < 8; i++) {
                        FutureTask<Integer> queued = new FutureTask<>(forbidden::incrementAndGet);
                        check(lane.submit(queued), "queued metadata");
                        pending.add(queued);
                    }
                    Future<?> exit = caller.submit(() -> {
                        lane.discardPending();
                        check(lane.submit(pause::countDown), "lifecycle pause enqueued");
                        lane.close(destroyed::countDown);
                        check(!lane.submitLatest("absolute-seek", forbidden::incrementAndGet), "closed lane accepts no commands");
                    });
                    exit.get(2, TimeUnit.SECONDS);
                    check(PlaybackNativeQueue.tryOpen() == null, "reopen before teardown");
                    check(destroyed.getCount() == 1, "destroy before native completion");
                    for (FutureTask<Integer> task : pending) check(task.isCancelled(), "pending metadata cancelled");
                    release.countDown();
                    await(destroyed, "native lane destroyed");
                    check(pause.getCount() == 1 && forbidden.get() == 0, "obsolete queued actions executed");
                } finally {
                    release.countDown();
                    lane.close(() -> {});
                }
            }
        } finally {
            caller.shutdownNow();
        }
        System.out.println("PASS 50 lifecycle exit/reopen cycles while native work blocked; stale commands cancelled");
    }

    // Run separately because fail-closed process ownership is intentionally permanent.
    private static void teardownFailure() throws Exception {
        PlaybackNativeQueue lane = open();
        CountDownLatch observed = new CountDownLatch(1);
        AtomicReference<Throwable> exception = new AtomicReference<>();
        Thread.setDefaultUncaughtExceptionHandler((thread, error) -> {
            exception.set(error);
            observed.countDown();
        });
        lane.close(() -> { throw new IllegalStateException("simulated native destruction failure"); });
        await(observed, "teardown exception");
        check(exception.get() instanceof IllegalStateException, "unexpected exception");
        check(PlaybackNativeQueue.tryOpen() == null, "failed destruction must retain ownership");
        check(!lane.submit(() -> {}), "closed queue must reject");
        System.out.println("PASS teardown failure remains fail-closed; no overlapping native session");
    }

    public static void main(String[] args) throws Exception {
        if (args.length == 1 && args[0].equals("--teardown-failure")) {
            teardownFailure();
            return;
        }
        bufferStress();
        delayedHttpRecovery();
        saturationAndConcurrentProducers();
        fullQueueReplacement();
        repeatedLifecycleExit();
        System.out.println("PASS Phase 4 host regression suite; no Android/MPV runtime assertions");
    }
}
