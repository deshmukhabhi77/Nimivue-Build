import eu.kanade.tachiyomi.ui.player.PlaybackNativeQueue;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicBoolean;

/** Portable check using the exact Android app's Java queue and deliberately blocked fake JNI. */
public final class NativePlaybackQueueCheck {
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static void await(CountDownLatch latch, String name) throws InterruptedException {
        check(latch.await(5, TimeUnit.SECONDS), name + " timed out");
    }

    private static PlaybackNativeQueue reacquire() throws InterruptedException {
        for (int i = 0; i < 500; i++) {
            PlaybackNativeQueue queue = PlaybackNativeQueue.tryOpen();
            if (queue != null) return queue;
            Thread.sleep(10);
        }
        throw new AssertionError("native ownership was not released");
    }

    public static void main(String[] args) throws Exception {
        PlaybackNativeQueue queue = PlaybackNativeQueue.tryOpen();
        check(queue != null && PlaybackNativeQueue.tryOpen() == null, "single owner");
        System.out.println("PASS single native session owner");

        CountDownLatch entered = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        CountDownLatch destroyed = new CountDownLatch(1);
        AtomicBoolean destroyPremature = new AtomicBoolean(false);
        AtomicInteger forbidden = new AtomicInteger();
        check(queue.submit(() -> {
            entered.countDown();
            try { release.await(); }
            catch (InterruptedException e) { throw new AssertionError("in-flight call interrupted"); }
        }), "first submit");
        await(entered, "native call entered");
        FutureTask<Integer> pending = new FutureTask<>(() -> { forbidden.incrementAndGet(); return 1; });
        check(queue.submit(pending), "pending future");
        int accepted = 1;
        for (int i = 0; i < 100; i++) {
            if (queue.submit(forbidden::incrementAndGet)) accepted++;
        }
        check(accepted == 64, "bounded queue capacity");
        System.out.println("PASS bounded queue under blocked native operation (64 pending)");

        // Execute close on an independent caller so deadlock or a synchronous wait fails this check.
        Thread closer = new Thread(() -> queue.close(() -> {
            if (release.getCount() != 0) destroyPremature.set(true);
            destroyed.countDown();
        }));
        closer.setDaemon(true);
        closer.start();
        closer.join(500);
        check(!closer.isAlive(), "close must not wait on native operation");
        check(pending.isCancelled(), "pending future cancelled");
        check(PlaybackNativeQueue.tryOpen() == null && !queue.submit(forbidden::incrementAndGet), "no stale/new owner during close");
        check(destroyed.getCount() == 1, "no destroy before in-flight call finishes");
        release.countDown();
        await(destroyed, "destroy");
        check(!destroyPremature.get() && forbidden.get() == 0, "destroy ordering and stale tasks discarded");
        System.out.println("PASS nonblocking close; stale work cancelled; destruction ordered");

        PlaybackNativeQueue second = reacquire();
        AtomicInteger order = new AtomicInteger();
        CountDownLatch normal = new CountDownLatch(2);
        check(second.submit(() -> { check(order.getAndIncrement() == 0, "first FIFO task"); normal.countDown(); }), "first");
        check(second.submit(() -> { check(order.getAndIncrement() == 1, "second FIFO task"); normal.countDown(); }), "second");
        await(normal, "FIFO execution");
        CountDownLatch secondDestroyed = new CountDownLatch(1);
        second.close(secondDestroyed::countDown);
        await(secondDestroyed, "second destroy");
        System.out.println("PASS release/reopen and FIFO sequencing");

        PlaybackNativeQueue third = reacquire();
        CountDownLatch held = new CountDownLatch(1), finish = new CountDownLatch(1), paused = new CountDownLatch(1);
        third.submit(() -> { held.countDown(); try { finish.await(); } catch (InterruptedException e) { throw new AssertionError(e); } });
        await(held, "fake active command");
        FutureTask<Integer> stale = new FutureTask<>(() -> 99);
        third.submit(stale);
        third.discardPending();
        check(stale.isCancelled(), "discard invalidates pending future");
        check(third.submit(paused::countDown), "lifecycle pause can be queued after discard");
        finish.countDown();
        await(paused, "prioritized pause");
        third.close(() -> {});
        System.out.println("PASS hidden-screen pause replaces queued stale work");

        PlaybackNativeQueue fourth = reacquire();
        CountDownLatch busy = new CountDownLatch(1), unblock = new CountDownLatch(1);
        CountDownLatch tailDone = new CountDownLatch(1);
        java.util.List<String> executed = new java.util.ArrayList<>();
        check(fourth.submit(() -> {
            busy.countDown();
            try { unblock.await(); } catch (InterruptedException e) { throw new AssertionError(e); }
        }), "block simulated native operation");
        await(busy, "native blocked during buffering");
        for (int i = 0; i < 1000; i++) {
            final int n = i;
            check(fourth.submitLatest("seek", () -> executed.add("seek:" + n)), "latest seek accepted");
        }
        check(fourth.submit(() -> executed.add("relative")), "relative seek ordering barrier");
        check(fourth.submitLatest("seek", () -> executed.add("wrong")), "first next absolute seek");
        check(fourth.submitLatest("seek", () -> executed.add("seek:last")), "replace next absolute seek");
        check(fourth.submitLatest("speed", () -> executed.add("speed:1")), "different kind barrier");
        check(fourth.submitLatest("speed", () -> executed.add("speed:2")), "replace speed");
        check(fourth.submitLatest("seek", () -> executed.add("seek:after-speed")), "preserve intervening speed");
        check(fourth.submit(tailDone::countDown), "ordinary command still accepted");
        unblock.countDown();
        await(tailDone, "all remaining commands");
        check(executed.equals(java.util.Arrays.asList("seek:999", "relative", "seek:last", "speed:2", "seek:after-speed")),
                "only adjacent pending updates combined, all barriers retained: " + executed);
        fourth.close(() -> {});
        System.out.println("PASS 1000 seeks coalesced; command ordering and remaining capacity preserved");

        PlaybackNativeQueue fifth = reacquire();
        CountDownLatch active = new CountDownLatch(1), finishActive = new CountDownLatch(1), latestDone = new CountDownLatch(1);
        AtomicInteger activeResult = new AtomicInteger();
        check(fifth.submitLatest("seek", () -> {
            active.countDown();
            try { finishActive.await(); } catch (InterruptedException e) { throw new AssertionError(e); }
            activeResult.incrementAndGet();
        }), "running latest operation");
        await(active, "latest operation entered");
        check(fifth.submitLatest("seek", () -> { activeResult.addAndGet(10); latestDone.countDown(); }), "new pending operation");
        finishActive.countDown();
        await(latestDone, "pending latest operation");
        check(activeResult.get() == 11, "in-flight task must never be replaced");
        fifth.close(() -> {});
        check(!fifth.submitLatest("seek", () -> {}), "closed queue rejects latest");
        System.out.println("PASS active command finishes; closed lane rejects updates");
    }
}
