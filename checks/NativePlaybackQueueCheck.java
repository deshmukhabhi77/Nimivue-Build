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
    }
}
