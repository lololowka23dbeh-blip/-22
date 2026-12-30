package com.example.webcampose.client;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

import java.net.DatagramPacket;
import java.net.DatagramSocket;
import java.net.InetAddress;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.atomic.AtomicReference;

/** Receives the pose as CSV over loopback UDP. No camera frames are sent to Minecraft. */
public final class PoseReceiver {
    public static final int PORT = 43125;
    private static final long STALE_AFTER_NANOS = 700_000_000L;
    private static final Logger LOGGER = LoggerFactory.getLogger("WebcamPose");
    private static final AtomicReference<PoseFrame> CURRENT = new AtomicReference<>(PoseFrame.ZERO);
    private static volatile long lastPacketNanos = 0L;
    private static volatile boolean started = false;

    private PoseReceiver() {}

    public static synchronized void start() {
        if (started) return;
        started = true;

        Thread thread = new Thread(PoseReceiver::receiveLoop, "WebcamPose-UDP");
        thread.setDaemon(true);
        thread.start();
        LOGGER.info("Webcam Pose listener starting on 127.0.0.1:{}", PORT);
    }

    public static PoseFrame latest() {
        long age = System.nanoTime() - lastPacketNanos;
        if (lastPacketNanos == 0L || age > STALE_AFTER_NANOS) {
            return PoseFrame.ZERO;
        }
        return CURRENT.get();
    }

    private static void receiveLoop() {
        byte[] buffer = new byte[512];
        try (DatagramSocket socket = new DatagramSocket(null)) {
            socket.setReuseAddress(true);
            socket.bind(new InetSocketAddress(InetAddress.getByName("127.0.0.1"), PORT));
            socket.setSoTimeout(1000);
            LOGGER.info("Webcam Pose listener ready. Start camera_bridge/start_camera.bat to connect.");

            while (!Thread.currentThread().isInterrupted()) {
                DatagramPacket packet = new DatagramPacket(buffer, buffer.length);
                try {
                    socket.receive(packet);
                    // Accept packets only from this computer.
                    if (!packet.getAddress().isLoopbackAddress()) continue;

                    String csv = new String(packet.getData(), packet.getOffset(), packet.getLength(), StandardCharsets.UTF_8).trim();
                    PoseFrame frame = parse(csv);
                    if (frame != null) {
                        CURRENT.set(frame);
                        lastPacketNanos = System.nanoTime();
                    }
                } catch (java.net.SocketTimeoutException ignored) {
                    // Periodic wake-up so the daemon thread can notice interruption.
                } catch (RuntimeException ex) {
                    LOGGER.debug("Ignoring malformed pose packet", ex);
                }
            }
        } catch (Exception ex) {
            LOGGER.error("Could not open local UDP port {}. Is another app using it?", PORT, ex);
        }
    }

    private static PoseFrame parse(String csv) {
        String[] values = csv.split(",");
        if (values.length != 13) return null;
        float[] v = new float[13];
        for (int i = 0; i < values.length; i++) {
            v[i] = Float.parseFloat(values[i].trim());
            if (!Float.isFinite(v[i])) return null;
        }
        return new PoseFrame(
                v[0], v[1], v[2], v[3], v[4],
                v[5], v[6], v[7], v[8],
                v[9], v[10], v[11], v[12]
        );
    }
}
