import { env } from '@/lib/env'

export type UploadedDocument = {
  id: string
  filename: string
  chunkCount: number
  threadId: string
  createdAt: string
}

export type UploadDocumentResponse = {
  taskId: string
}

export type UploadTaskStatus = {
  taskId: string
  filename: string
  status: 'queued' | 'processing' | 'completed' | 'failed'
  progress: number
  stage: string
  message: string
  error: string | null
  document: UploadedDocument | null
  threadId: string | null
}

const DOCUMENT_CACHE_KEY = 'module1.documents'
const DOCUMENT_CACHE_TTL_MS = 30_000

function readDocumentCache(): UploadedDocument[] | null {
  try {
    const raw = window.sessionStorage.getItem(DOCUMENT_CACHE_KEY)
    if (!raw) return null
    const cache = JSON.parse(raw) as { expiresAt: number; documents: UploadedDocument[] }
    if (cache.expiresAt < Date.now()) return null
    return cache.documents
  } catch {
    return null
  }
}

function writeDocumentCache(documents: UploadedDocument[]): void {
  window.sessionStorage.setItem(
    DOCUMENT_CACHE_KEY,
    JSON.stringify({ expiresAt: Date.now() + DOCUMENT_CACHE_TTL_MS, documents }),
  )
}

export function getCachedDocuments(): UploadedDocument[] | null {
  return readDocumentCache()
}

export function invalidateDocumentCache(): void {
  window.sessionStorage.removeItem(DOCUMENT_CACHE_KEY)
}

export async function listDocuments(): Promise<UploadedDocument[]> {
  const response = await fetch(`${env.apiBaseUrl}/documents`)
  if (!response.ok) throw new Error('无法加载已上传文件')
  const data = await response.json() as { documents: UploadedDocument[] }
  writeDocumentCache(data.documents)
  return data.documents
}

export async function uploadDocument(file: File): Promise<UploadDocumentResponse> {
  const form = new FormData()
  form.append('file', file)
  const response = await fetch(`${env.apiBaseUrl}/documents/upload`, {
    method: 'POST',
    body: form,
  })
  if (!response.ok) {
    const body = await response.json().catch(() => null) as { detail?: string } | null
    throw new Error(body?.detail ?? '文件上传失败')
  }
  return await response.json() as UploadDocumentResponse
}

export async function getUploadTaskStatus(taskId: string): Promise<UploadTaskStatus> {
  const response = await fetch(`${env.apiBaseUrl}/documents/tasks/${taskId}`)
  if (!response.ok) {
    throw new Error('无法查询文件处理进度')
  }
  return await response.json() as UploadTaskStatus
}
