package com.example.webcampose.client;

/** Immutable pose sample received from the local webcam bridge. All angles are radians. */
public final class PoseFrame {
    public static final PoseFrame ZERO = new PoseFrame(
            0, 0, 0, 0, 0,
            0, 0, 0, 0,
            0, 0, 0, 0
    );

    public final float headYaw;
    public final float headPitch;
    public final float bodyYaw;
    public final float bodyPitch;
    public final float bodyRoll;
    public final float leftArmRaise;
    public final float rightArmRaise;
    public final float leftArmForward;
    public final float rightArmForward;
    public final float leftLegForward;
    public final float rightLegForward;
    public final float leftLegSide;
    public final float rightLegSide;

    public PoseFrame(float headYaw, float headPitch, float bodyYaw, float bodyPitch, float bodyRoll,
                     float leftArmRaise, float rightArmRaise, float leftArmForward, float rightArmForward,
                     float leftLegForward, float rightLegForward, float leftLegSide, float rightLegSide) {
        this.headYaw = headYaw;
        this.headPitch = headPitch;
        this.bodyYaw = bodyYaw;
        this.bodyPitch = bodyPitch;
        this.bodyRoll = bodyRoll;
        this.leftArmRaise = leftArmRaise;
        this.rightArmRaise = rightArmRaise;
        this.leftArmForward = leftArmForward;
        this.rightArmForward = rightArmForward;
        this.leftLegForward = leftLegForward;
        this.rightLegForward = rightLegForward;
        this.leftLegSide = leftLegSide;
        this.rightLegSide = rightLegSide;
    }
}
