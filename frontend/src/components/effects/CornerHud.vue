<template>
  <div class="fx-hud" aria-hidden="true">
    <span class="fx-hud__c fx-hud__tl"></span>
    <span class="fx-hud__c fx-hud__tr"></span>
    <span class="fx-hud__c fx-hud__bl"></span>
    <span class="fx-hud__c fx-hud__br"></span>
  </div>
</template>

<style scoped>
/* Four corner brackets — a subtle "HUD frame" for the big-screen feel. */
.fx-hud { position: absolute; inset: 14px; pointer-events: none; }
.fx-hud__c { position: absolute; width: 22px; height: 22px; border: 2px solid rgba(110, 243, 211, 0.4); }
.fx-hud__tl { top: 0; left: 0; border-right: none; border-bottom: none; }
.fx-hud__tr { top: 0; right: 0; border-left: none; border-bottom: none; }
.fx-hud__bl { bottom: 0; left: 0; border-right: none; border-top: none; }
.fx-hud__br { bottom: 0; right: 0; border-left: none; border-top: none; }
</style>
