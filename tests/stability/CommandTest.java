package com.jack.fusiondual;
import java.util.concurrent.CountDownLatch;

public class CommandTest {
    public static void main(String[] args) throws Exception {
        EmuCommand queued = new EmuCommand(() -> { throw new AssertionError("late mutation"); });
        if (queued.await(1)) throw new AssertionError();
        queued.run();

        CountDownLatch entered = new CountDownLatch(1);
        int[] result = {0};
        EmuCommand running = new EmuCommand(() -> {
            entered.countDown();
            try { Thread.sleep(80); } catch (InterruptedException e) { throw new AssertionError(); }
            result[0]++;
        });
        Thread worker = new Thread(running);
        worker.start();
        entered.await();
        if (!running.await(1) || result[0] != 1) throw new AssertionError();
        worker.join();
        System.out.println("PASS: queued cancellation and in-flight completion");
    }
}
