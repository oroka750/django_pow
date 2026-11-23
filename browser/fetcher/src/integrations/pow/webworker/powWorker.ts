/// <reference lib="webworker" />

import { type PowWorkerRequest } from "../helpers/structs"
import { PowWorkerBackendAPI } from "./powWorkerBackend"


const manager: PowWorkerBackendAPI = await PowWorkerBackendAPI.construct()

self.onmessage = async (event: MessageEvent<PowWorkerRequest>) => {
  const response = await manager.dispatch(event.data)
  self.postMessage(
    response,
    response.transfer ?? []
  )
}
