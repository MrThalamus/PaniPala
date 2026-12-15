/** The PaniPala app mark (public/logo.png). Decorative: the app name is always shown next to it. */
export default function Logo({ className = 'h-8 w-8' }: { className?: string }) {
  return <img src="/logo.png" alt="" aria-hidden="true" width={192} height={192} className={`shrink-0 ${className}`} />
}
