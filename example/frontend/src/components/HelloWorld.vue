<template>
  <v-container class="fill-height d-flex flex-column justify-center" max-width="1100">
    <div>
      <div class="mb-8 text-center">
        <div class="text-body-medium font-weight-light mb-n1">Welcome to</div>
        <div class="text-display-medium font-weight-bold">django-pow</div>
      </div>

      <v-row>
        <v-col cols="12">
          <v-card
            class="py-4"
            :color="powStatusColor"
            rounded="lg"
            variant="tonal"
          >
            <template #prepend>
              <v-avatar class="ml-2 mr-4" icon="mdi-rocket-launch-outline" size="60" variant="tonal" />
            </template>

            <template #image>
              <v-img position="top right" />
            </template>

            <template #title>
              <div class="d-flex align-center">
                <div class="my-title text-headline-medium font-weight-bold">
                  Pow status: {{ powStatusValue }}
                </div>
                
                <v-progress-circular
                  v-if="powStatusValue === 'CALCULATING'"
                  class="ml-4"
                  indeterminate
                  color="yellow"
                  size="24"
                  width="3"
                />
              </div>

              <div class="my-title text-body-medium font-weight-bold">
                Main thread FPS: {{ fps }}
              </div>

              <div
                v-if="errorMsg"
                class="my-title text-body-medium font-weight-bold"
              >
                Error Message: {{ errorMsg }}
              </div>
            </template>
          </v-card>
        </v-col>

        <v-col v-for="link in links" :key="link.title" cols="12">
          <v-card
            append-icon="mdi-arrow-right"
            class="py-4"
            color="surface-variant"
            rounded="lg"
            :subtitle="link.subtitle"
            :title="link.title"
            variant="tonal"
            @click="link.action()"
          >
            <template #prepend>
              <v-avatar
                class="ml-2 mr-4"
                :icon="link.icon"
                size="60"
                variant="tonal"
              />
            </template>

            <template v-if="link.title === 'Custom Difficulty'" #text>
              <div class="px-4" @click.stop>
                <div class="d-flex justify-space-between">
                  <span>Difficulty</span>
                  <strong>{{ customDifficultyInput }}</strong>
                </div>

                <v-slider
                  v-model="customDifficultyInput"
                  :min="1"
                  :max="32"
                  :step="1"
                  thumb-label
                  :color="customDifficultyColor"
                />
              </div>
            </template>
          </v-card>
        </v-col>
      </v-row>
    </div>
  </v-container>
</template>

<script setup lang="ts">
import { fetcher } from '@/lib/fetcher';
import { powMiddleware } from '@/lib/fetcher';
import { computed, ref } from 'vue';

const errorMsg = ref<string | null>(null);

type PowStatusValueType =
  | 'IDLE'
  | 'CALCULATING'
  | 'ERROR'

const powStatusValue = computed<PowStatusValueType>(() => {
  if (errorMsg.value) return "ERROR";
  return powMiddleware.isRotating.value ? 'CALCULATING' : 'IDLE';
});

const powStatusColor = computed(() => {
  switch (powStatusValue.value) {
    case 'ERROR':
      return 'red';
    case 'CALCULATING':
      return 'yellow';
    case 'IDLE':
      return 'green'
  }
})

const fetchVue = async (
  input: RequestInfo | URL,
  init?: RequestInit
) => {
  try {
    const response = await fetcher.fetch(input, init);

    if (!response.ok) {
      let message = `HTTP Error: ${response.status}`;

      try {
        const data = await response.json();

        if (
          typeof data === 'object' &&
          data !== null &&
          typeof data.error === 'string'
        ) {
          message = data.error;
        }
      } catch {}

      throw new Error(message);
    }

    errorMsg.value = null;
    return response;

  } catch (error) {
    console.error(error);
    errorMsg.value = error instanceof Error
      ? error.message
      : String(error);

    return null;
  }
};

const hitInitPow = () => fetchVue('/pow/init/');
const hitProtected = () => fetchVue('/pow/protected/');

const customDifficultyInput = ref<number>(20);
const customDifficultyColor = computed(() => {
  if (customDifficultyInput.value > 22) return 'red';
  if (customDifficultyInput.value > 18) return 'yellow';
  return 'primary';
});
const hitCustom = () => fetchVue(
  '/pow/custom-difficulty-challenge/',
  {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ difficulty: customDifficultyInput.value}),
  },
);

const links = [
  {
    icon: 'mdi-shield-lock-outline',
    subtitle: 'Hit a protected endpoint.',
    title: 'Protected Endpoint',
    action: hitProtected,
  },
  {
    icon: 'mdi-tune',
    subtitle: 'Try pow with custom difficulty',
    title: 'Custom Difficulty',
    action: hitCustom,
  },
]



import { onMounted, onUnmounted } from 'vue';

const fps = ref(0);

let animationFrameId: number | null = null;
let previousTimestamp = 0;
let frameCount = 0;

function measureFPS(timestamp: number) {
  if (previousTimestamp === 0) {
    previousTimestamp = timestamp;
  }

  frameCount++;

  const elapsed = timestamp - previousTimestamp;

  // 1秒ごとに FPS を更新
  if (elapsed >= 1000) {
    fps.value = Math.round(frameCount * 1000 / elapsed);

    frameCount = 0;
    previousTimestamp = timestamp;
  }

  animationFrameId = requestAnimationFrame(measureFPS);
}

onMounted(() => {
  animationFrameId = requestAnimationFrame(measureFPS);
});

onUnmounted(() => {
  if (animationFrameId !== null) {
    cancelAnimationFrame(animationFrameId);
  }
});
</script>
