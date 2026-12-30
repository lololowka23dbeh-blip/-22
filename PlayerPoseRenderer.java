package com.example.webcampose.client;

import com.example.webcampose.WebcamPoseMod;
import net.minecraft.client.Minecraft;
import net.minecraft.client.model.PlayerModel;
import net.minecraftforge.api.distmarker.Dist;
import net.minecraftforge.client.event.RenderPlayerEvent;
import net.minecraftforge.eventbus.api.SubscribeEvent;
import net.minecraftforge.fml.common.Mod;

@Mod.EventBusSubscriber(modid = WebcamPoseMod.MODID, bus = Mod.EventBusSubscriber.Bus.FORGE, value = Dist.CLIENT)
public final class PlayerPoseRenderer {
    private PlayerPoseRenderer() {}

    @SubscribeEvent
    public static void onPlayerRender(RenderPlayerEvent.Pre event) {
        // First version animates only the local player's avatar.
        if (event.getEntity() != Minecraft.getInstance().player) return;
        PlayerModel<?> model = event.getRenderer().getModel();
        PoseFrame pose = PoseReceiver.latest();

        // Add webcam offsets to the regular Minecraft animation rather than replacing it.
        model.head.yRot += pose.headYaw;
        model.head.xRot += pose.headPitch;

        model.body.yRot += pose.bodyYaw;
        model.body.xRot += pose.bodyPitch;
        model.body.zRot += pose.bodyRoll;

        // Raise arms sideways, and use X rotation for a forward/back movement.
        model.leftArm.zRot += pose.leftArmRaise;
        model.rightArm.zRot += pose.rightArmRaise;
        model.leftArm.xRot += pose.leftArmForward;
        model.rightArm.xRot += pose.rightArmForward;

        // Legs are driven by hip/knee tracking when they are visible to the camera.
        model.leftLeg.xRot += pose.leftLegForward;
        model.rightLeg.xRot += pose.rightLegForward;
        model.leftLeg.zRot += pose.leftLegSide;
        model.rightLeg.zRot += pose.rightLegSide;
    }
}
