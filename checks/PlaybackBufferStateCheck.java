import eu.kanade.tachiyomi.ui.player.PlaybackBufferState;
import static eu.kanade.tachiyomi.ui.player.PlaybackBufferState.Event.*;

/** Exercises the exact app reducer without Android or a live stream. */
public final class PlaybackBufferStateCheck {
    private static void check(boolean value, String message) {
        if (!value) throw new AssertionError(message);
    }

    private static PlaybackBufferState loaded() {
        return PlaybackBufferState.initial().apply(SUBMIT).apply(START).apply(LOADED);
    }

    public static void main(String[] args) {
        PlaybackBufferState state = PlaybackBufferState.initial();
        check(state.isLoading(), "initial source resolution");
        check(state.apply(CACHE_READY).apply(SEEK_READY).isLoading(), "old false callbacks cannot end startup");
        state = state.apply(SUBMIT).apply(START);
        check(state.isLoading(), "still loading until file is loaded");
        state = state.apply(LOADED);
        check(!state.isLoading(), "file ready without seek/cache wait");
        System.out.println("PASS startup is independent of cache and seek events");

        state = state.apply(CACHE_WAIT).apply(SEEK).apply(CACHE_READY);
        check(state.isLoading(), "cache recovery must not erase seek");
        check(!state.apply(SEEK_READY).isLoading(), "seek recovery");
        state = loaded().apply(SEEK).apply(CACHE_WAIT).apply(SEEK_READY);
        check(state.isLoading(), "seek recovery must not erase cache wait");
        check(state.apply(RESTART).isLoading(), "playback restart must not erase active cache wait");
        check(!state.apply(CACHE_READY).isLoading(), "cache recovery after restart");
        check(!loaded().apply(SEEK).apply(RESTART).isLoading(), "native restart can finish seek");
        System.out.println("PASS simultaneous cache and seek recovery in both orders");

        state = PlaybackBufferState.initial().apply(SUBMIT).apply(START).apply(CACHE_WAIT).apply(LOADED);
        check(state.isLoading(), "file loaded does not clear cache starvation");
        check(!state.apply(CACHE_READY).isLoading(), "initial starvation recovers");
        check(state.apply(LOADED) == state, "duplicate file-loaded event ignored");
        System.out.println("PASS initial cache wakeup and duplicate file events");

        state = loaded().apply(CACHE_WAIT).apply(REQUEST);
        check(state.apply(END) == state, "old END while resolving does not terminate replacement");
        check(state.apply(LOADED) == state && state.apply(START) == state, "old load activity during resolution ignored");
        state = state.apply(SUBMIT);
        check(state.apply(END) == state && state.apply(CACHE_READY) == state, "old END/cache while queued");
        check(!state.apply(START).apply(LOADED).isLoading(), "replacement clears old flags");
        System.out.println("PASS replacement request ignores previous-file terminal events before START");

        state = loaded().apply(CACHE_WAIT).apply(SEEK).apply(END);
        check(!state.isLoading(), "END resets spinner");
        check(state.apply(CACHE_WAIT).apply(SEEK) == state, "late callbacks after terminal event ignored");
        check(!PlaybackBufferState.initial().apply(FAILED).isLoading(), "source preparation failure ends loading");
        check(!PlaybackBufferState.initial().apply(SUBMIT).apply(FAILED).isLoading(), "queue failure ends loading");
        check(state.apply(REQUEST).isLoading(), "manual retry starts fresh");
        System.out.println("PASS terminal and manual retry states");
    }
}
