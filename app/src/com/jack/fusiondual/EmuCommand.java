package com.jack.fusiondual;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicBoolean;

/** A timeout may cancel queued work. Once claimed, report its actual result. */
final class EmuCommand implements Runnable {
    private final Runnable action;
    private final AtomicBoolean claimed = new AtomicBoolean();
    private final CountDownLatch done = new CountDownLatch(1);

    EmuCommand(Runnable action) { this.action = action; }

    public void run() {
        if (!claimed.compareAndSet(false, true)) return;
        try { action.run(); } finally { done.countDown(); }
    }

    boolean await(long ms) {
        boolean interrupted = false;
        try {
            try { if (done.await(ms, TimeUnit.MILLISECONDS)) return true; }
            catch (InterruptedException e) { interrupted = true; }
            if (claimed.compareAndSet(false, true)) return false;
            for (;;) {
                try { done.await(); return true; }
                catch (InterruptedException e) { interrupted = true; }
            }
        } finally {
            if (interrupted) Thread.currentThread().interrupt();
        }
    }
}
