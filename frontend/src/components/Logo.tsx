import { cn } from '@/lib/utils'

type LogoProps = {
  className?: string
}

export function LogoMark({ className }: LogoProps) {
  return (
    <span
      className={cn(
        'flex size-8 shrink-0 items-center justify-center overflow-hidden rounded-lg bg-white p-1.5',
        className,
      )}
    >
      <img src="/log.png" alt="" className="size-full object-contain" />
    </span>
  )
}

export function Logo({ className }: LogoProps) {
  return (
    <div className={cn('flex items-center gap-2.5', className)}>
      <LogoMark />
      <div className="flex flex-col leading-none">
        <span className="text-sm font-semibold tracking-tight text-foreground">
          AI Search Workspace
        </span>
        <span className="text-xs text-muted-foreground">你的文档研究助手</span>
      </div>
    </div>
  )
}
