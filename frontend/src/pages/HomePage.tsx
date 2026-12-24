import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FileText, Loader2, Upload } from 'lucide-react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Card, CardContent } from '@/components/ui/card'
import { LogoMark } from '@/components/Logo'
import {
  getCachedDocuments,
  invalidateDocumentCache,
  listDocuments,
  getUploadTaskStatus,
  uploadDocument,
  type UploadedDocument,
  type UploadTaskStatus,
} from '@/lib/documents'

export function HomePage() {
  const navigate = useNavigate()
  const inputRef = useRef<HTMLInputElement>(null)
  const [documents, setDocuments] = useState<UploadedDocument[]>(
    () => getCachedDocuments() ?? [],
  )
  const [isLoading, setIsLoading] = useState(() => getCachedDocuments() === null)
  const [isUploading, setIsUploading] = useState(false)
  const [uploadTask, setUploadTask] = useState<UploadTaskStatus | null>(null)

  useEffect(() => {
    void listDocuments()
      .then(setDocuments)
      .catch((error) => toast.error(error instanceof Error ? error.message : '无法加载文件'))
      .finally(() => setIsLoading(false))
  }, [])

  async function handleUpload(file: File) {
    const filename = file.name.toLowerCase()
    if (
      !filename.endsWith('.md')
      && !filename.endsWith('.pdf')
      && !filename.endsWith('.txt')
      && !filename.endsWith('.html')
      && !filename.endsWith('.htm')
    ) {
      toast.error('仅支持 Markdown (.md)、PDF (.pdf)、文本 (.txt) 和网页 (.html/.htm) 文件')
      return
    }
    if (file.size > 20 * 1024 * 1024) {
      toast.error('单个文件不能超过 20 MB')
      return
    }

    setIsUploading(true)
    setUploadTask(null)
    try {
      const result = await uploadDocument(file)
      while (true) {
        const task = await getUploadTaskStatus(result.taskId)
        setUploadTask(task)
        if (task.status === 'completed') {
          invalidateDocumentCache()
          if (task.document) {
            setDocuments((current) => [task.document!, ...current])
          }
          toast.success('文件已上传并建立索引')
          if (task.threadId) {
            navigate(`/chats/${task.threadId}`)
          }
          break
        }
        if (task.status === 'failed') {
          throw new Error(task.error || '文件处理失败')
        }
        await new Promise((resolve) => window.setTimeout(resolve, 1000))
      }
    } catch (error) {
      toast.error(error instanceof Error ? error.message : '文件上传失败')
    } finally {
      setIsUploading(false)
      if (inputRef.current) inputRef.current.value = ''
    }
  }

  return (
    <main className="min-h-svh bg-background">
      <header className="flex h-14 items-center border-b px-5">
        <div className="flex items-center gap-2">
          <LogoMark className="size-7" />
          <span className="font-medium">AI Research WorkSpace</span>
        </div>
      </header>

      <div className="mx-auto w-full max-w-5xl space-y-8 px-5 py-10">
        <section className="space-y-2">
          <h1 className="text-2xl font-semibold tracking-tight">资料管理</h1>
          <p className="text-sm text-muted-foreground">上传本地 Markdown、PDF、TXT 或 HTML 文件，并针对每份资料开始问答。</p>
        </section>

        <Card className="border-dashed">
          <CardContent className="flex items-center justify-between gap-4 p-5">
            <div className="flex items-center gap-3">
              <div className="flex size-10 items-center justify-center rounded-lg bg-muted">
                <Upload className="size-5 text-muted-foreground" />
              </div>
              <div>
                <p className="font-medium">上传文档</p>
                <p className="text-sm text-muted-foreground">支持 .md、.pdf、.txt、.html、.htm，单文件不超过 20 MB</p>
              </div>
            </div>
            <input
              ref={inputRef}
              type="file"
              accept=".md,.pdf,.txt,.html,.htm,text/markdown,application/pdf,text/plain,text/html"
              className="hidden"
              onChange={(event) => {
                const file = event.target.files?.[0]
                if (file) void handleUpload(file)
              }}
            />
            <Button
              onClick={() => inputRef.current?.click()}
              disabled={isUploading}
              className="gap-2"
            >
              {isUploading ? <Loader2 className="size-4 animate-spin" /> : <Upload className="size-4" />}
              {isUploading ? '处理中…' : '选择文件'}
            </Button>
          </CardContent>
          {uploadTask ? (
            <div className="border-t px-5 py-4">
              <div className="mb-2 flex items-center justify-between gap-3 text-sm">
                <span className="truncate font-medium">{uploadTask.filename}</span>
                <span className="shrink-0 text-muted-foreground">{uploadTask.progress}%</span>
              </div>
              <div
                className="h-2 overflow-hidden rounded-full bg-muted"
                role="progressbar"
                aria-label="文件处理进度"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={uploadTask.progress}
              >
                <div
                  className="h-full rounded-full bg-primary transition-[width] duration-500"
                  style={{ width: `${uploadTask.progress}%` }}
                />
              </div>
              <p className="mt-2 text-xs text-muted-foreground">{uploadTask.message}</p>
            </div>
          ) : null}
        </Card>

        <section className="space-y-3">
          <h2 className="font-medium">已上传文件</h2>
          {isLoading ? (
            <p className="text-sm text-muted-foreground">加载中…</p>
          ) : documents.length === 0 ? (
            <p className="rounded-lg border py-10 text-center text-sm text-muted-foreground">暂无已上传文件</p>
          ) : (
            <div className="grid gap-3 sm:grid-cols-2">
              {documents.map((document) => (
                <button
                  key={document.id}
                  type="button"
                  onClick={() => navigate(`/chats/${document.threadId}`)}
                  className="flex items-center gap-3 rounded-lg border p-4 text-left transition-colors hover:bg-muted/50"
                >
                  <div className="flex size-9 shrink-0 items-center justify-center rounded-md bg-muted">
                    <FileText className="size-4" />
                  </div>
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium">{document.filename}</p>
                    <p className="text-xs text-muted-foreground">{document.chunkCount} 个文本块</p>
                  </div>
                </button>
              ))}
            </div>
          )}
        </section>
      </div>
    </main>
  )
}
