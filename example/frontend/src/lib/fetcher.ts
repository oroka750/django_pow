import { Fetcher } from "@fetcher/src/fetcher.js";
import { PowMiddleware } from "@fetcher/src/integrations/pow/middlewares.js";
import { CsrfMiddleware } from "@fetcher/src/integrations/csrf/middlewares.js";
import { ref } from "vue";

class PowMiddlewareVue extends PowMiddleware{
    isRotating = ref(false);
    override signalStatusUpdate(): void {
        this.isRotating.value = this.rotations > 0;
    }
}

export const csrfMiddleware = new CsrfMiddleware()
export const powMiddleware = new PowMiddlewareVue()

export const fetcher = new Fetcher([
    csrfMiddleware,
    powMiddleware
])