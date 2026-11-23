import { describe, it, expect, vi, beforeEach, afterEach } from 'vitest'
import { PowMiddleware } from '../../../../../example/django_pow/browser/fetcher/src/integrations/pow/middlewares'
import { PowRequest, PowRequestStatusCode, PowResponse, PowOptions, HashAlgorithm } from '../../../../../example/django_pow/browser/fetcher/src/integrations/pow/helpers/structs'
import { PowWorkerFrontendAPI } from '../../../../../example/django_pow/browser/fetcher/src/integrations/pow/webworker/powWorkerFrontend'

const { mockWorkerSolve } = vi.hoisted(() => ({
  mockWorkerSolve: vi.fn(),
}))

vi.mock('../../../packages/integrations/pow/webworker/powWorkerFrontend', () => ({
  PowWorkerFrontendAPI: vi.fn().mockImplementation(function () {
    return {
      solvePow: mockWorkerSolve,
    }
  }),
}))

// Mock storage for Node / test environment
class MockStorage implements Storage {
  private store = new Map<string, string>()
  get length() { return this.store.size }
  clear() { this.store.clear() }
  getItem(key: string) { return this.store.get(key) ?? null }
  key(index: number) { return Array.from(this.store.keys())[index] ?? null }
  removeItem(key: string) { this.store.delete(key) }
  setItem(key: string, value: string) { this.store.set(key, value) }
}

const mockStorage = new MockStorage()

// Helper factory to create a valid PowOptions instance for testing
const createTestOptions = () => {
  return new PowOptions(
    new Uint8Array([1, 2, 3]), // challenge
    1,                         // nonceMinSize
    8,                         // nonceMaxSize
    1,                         // difficulty
    0,                         // timein
    300,                       // timeout
    Math.floor(Date.now() / 1000), // signingTime
    HashAlgorithm.SHA256,      // algorithm
    new Uint8Array([4, 5, 6]), // signature
  )
}

describe('PowMiddleware', () => {
  let middleware: PowMiddleware

  const endpoint = 'https://example.com/api/v1/test'
  const headerReq = 'X-Pow-Request'
  const headerRes = 'X-Pow-Response'

  beforeEach(() => {
    vi.clearAllMocks()
    mockStorage.clear()

    if (typeof globalThis.localStorage === 'undefined') {
      vi.stubGlobal('localStorage', mockStorage)
    }
    if (typeof globalThis.sessionStorage === 'undefined') {
      vi.stubGlobal('sessionStorage', mockStorage)
    }

    mockWorkerSolve.mockImplementation(async () => {
      await new Promise((resolve) => setTimeout(resolve, 10))
      return new Uint8Array([1, 2, 3])
    })

    middleware = new PowMiddleware(
      headerReq,
      headerRes,
    )
    ;(middleware as any).storage = mockStorage
  })

  afterEach(() => {
    vi.restoreAllMocks()
  })

  it('should initialize with default headers when arguments omitted', () => {
    const defaultMiddleware = new PowMiddleware()
    expect(defaultMiddleware.httpHeaderPowRequest).toBe('X-POWRequest')
    expect(defaultMiddleware.httpHeaderPowResponse).toBe('X-POWResponse')
  })

  it('should pass request through without modifications if currentPowResponse is null', async () => {
    const request = new Request(endpoint, {
      method: 'GET',
    })

    const processedRequest = await middleware.processRequest(request)
    expect(processedRequest.headers.has(headerRes)).toBe(false)
  })

  it('should attach X-Pow-Response header if currentPowResponse is present in storage', async () => {
    const options = createTestOptions()
    const mockResponse = new PowResponse(options, new Uint8Array([1]))

    mockStorage.setItem('currentPowResponse', mockResponse.toJSON())

    const request = new Request(endpoint, {
      method: 'GET',
    })

    const processedRequest = await middleware.processRequest(request)
    expect(processedRequest.headers.get(headerRes)).toBe(mockResponse.toJSON())
  })

  it('should ignore responses that do not contain an X-Pow-Request header', async () => {
    const request = new Request(endpoint)
    const response = new Response('OK', { status: 200 })

    const [res, req] = await middleware.processResponse(response, request)
    expect(res.status).toBe(200)
    expect(req).toBe(request)
    expect(mockWorkerSolve).not.toHaveBeenCalled()
  })

  it('should pre-solve in the background when SUGGESTED status arrives', async () => {
    const options = createTestOptions()
    const powReq = new PowRequest(options, PowRequestStatusCode.SUGGESTED)
    const request = new Request(endpoint)
    const response = new Response('OK', {
      status: 200,
      headers: { [headerReq]: powReq.toJSON() },
    })

    await middleware.processResponse(response, request)

    // Wait for the background rotation promise
    await (middleware as any).rotationsLocal

    // Verify worker was triggered in background and next response stored
    expect(mockWorkerSolve).toHaveBeenCalledTimes(1)
    expect(mockStorage.getItem('nextPowResponse')).not.toBeNull()
  })

  it('should block, solve, and retry when REQUIRED status arrives on 403', async () => {
    const options = createTestOptions()
    const powReq = new PowRequest(options, PowRequestStatusCode.REQUIRED)

    const initialResponse = new Response('Forbidden', {
      status: 403,
      headers: { [headerReq]: powReq.toJSON() },
    })

    const successRetryResponse = new Response('Success after retry', {
      status: 200,
    })

    // Mock global fetch for the retry attempt
    const globalFetchMock = vi.fn().mockResolvedValue(successRetryResponse)
    vi.stubGlobal('fetch', globalFetchMock)

    const request = new Request(endpoint)

    const [res] = await middleware.processResponse(initialResponse, request)

    expect(mockWorkerSolve).toHaveBeenCalledTimes(1)
    expect(globalFetchMock).toHaveBeenCalledTimes(1)
    expect(res.status).toBe(200)
    expect(await res.text()).toBe('Success after retry')
    expect(mockStorage.getItem('currentPowResponse')).not.toBeNull()
  })

  it('should throw an error if retry also results in a REQUIRED rejection', async () => {
    const options = createTestOptions()
    const powReq = new PowRequest(options, PowRequestStatusCode.REQUIRED)

    const initialResponse = new Response('Forbidden', {
      status: 403,
      headers: { [headerReq]: powReq.toJSON() },
    })

    const failedRetryResponse = new Response('Still Forbidden', {
      status: 403,
      headers: { [headerReq]: powReq.toJSON() }, // Still requires PoW
    })

    const globalFetchMock = vi.fn().mockResolvedValue(failedRetryResponse)
    vi.stubGlobal('fetch', globalFetchMock)

    const request = new Request(endpoint)

    await expect(
      middleware.processResponse(initialResponse, request)
    ).rejects.toThrowError('PoW response was rejected after retry.')
  })

  it('should prevent duplicate worker calls during concurrent REQUIRED responses', async () => {
    const options = createTestOptions()
    const powReq = new PowRequest(options, PowRequestStatusCode.REQUIRED)

    const initialResponse1 = new Response('Forbidden', {
      status: 403,
      headers: { [headerReq]: powReq.toJSON() },
    })
    const initialResponse2 = new Response('Forbidden', {
      status: 403,
      headers: { [headerReq]: powReq.toJSON() },
    })

    const successResponse = new Response('OK', { status: 200 })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(successResponse))

    const request1 = new Request(endpoint)
    const request2 = new Request(endpoint)

    // Fire two concurrent response processing tasks
    await Promise.all([
      middleware.processResponse(initialResponse1, request1),
      middleware.processResponse(initialResponse2, request2),
    ])

    // Due to mutex protection, worker solve should only execute once
    expect(mockWorkerSolve).toHaveBeenCalledTimes(1)
  })
})
