'use client'

import { useState } from 'react'
import { MAX_TAG_LENGTH, addTag, cleanTag, matchingTags, type TagCount } from '@/lib/savedStudy/tags'

interface Props {
  value: string[]
  all: TagCount[]
  onChange: (tags: string[]) => void
  label: string
  allowCreate?: boolean
  floating?: boolean
  autoFocus?: boolean
}

export default function TagField({ value, all, onChange, label, allowCreate = false, floating = false, autoFocus = false }: Props) {
  const [query, setQuery] = useState('')
  const [open, setOpen] = useState(false)
  const [active, setActive] = useState(0)

  const typed = cleanTag(query)
  const known = [...all.map((t) => t.name), ...value].some((name) => name.toLowerCase() === typed.toLowerCase())
  const options: { key: string; name: string; label: string; count?: number }[] = matchingTags(all, value, query).map((t) => ({
    key: t.name,
    name: t.name,
    label: t.name,
    count: t.count,
  }))
  if (allowCreate && typed && !known) options.push({ key: ' new', name: typed, label: `Create “${typed}”` })
  const highlighted = Math.min(active, Math.max(0, options.length - 1))

  const pick = (name: string) => {
    onChange(addTag(value, all, name))
    setQuery('')
    setActive(0)
  }

  const onKeyDown = (e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Enter') {
      e.preventDefault()
      if (open && options[highlighted]) pick(options[highlighted].name)
    } else if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault()
      setOpen(true)
      setActive(Math.max(0, Math.min(options.length - 1, highlighted + (e.key === 'ArrowDown' ? 1 : -1))))
    } else if (e.key === 'Escape' && (open || query)) {
      e.stopPropagation()
      setOpen(false)
      setQuery('')
    } else if (e.key === 'Backspace' && query === '' && value.length > 0) {
      onChange(value.slice(0, -1))
    }
  }

  return (
    <div
      style={{ position: 'relative' }}
      onBlur={(e) => {
        if (e.currentTarget.contains(e.relatedTarget as Node | null)) return
        if (allowCreate && typed) pick(typed)
        setOpen(false)
        setQuery('')
      }}
    >
      <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: 6, minHeight: 40, padding: '4px 8px', background: '#fff', border: '1px solid #d9d6cf', borderRadius: 8 }}>
        {value.map((tag) => (
          <button
            key={tag}
            type="button"
            onMouseDown={(e) => e.preventDefault()}
            onClick={() => onChange(value.filter((t) => t !== tag))}
            aria-label={`Remove tag ${tag}`}
            style={{ minHeight: 28, padding: '0 10px', border: 'none', borderRadius: 999, background: '#2f6db0', color: '#fff', fontSize: 12, fontWeight: 600, cursor: 'pointer' }}
          >
            {tag} ×
          </button>
        ))}
        <input
          value={query}
          autoFocus={autoFocus}
          maxLength={MAX_TAG_LENGTH}
          placeholder={value.length === 0 ? label : ''}
          aria-label={label}
          onChange={(e) => {
            setQuery(e.target.value)
            setOpen(true)
            setActive(0)
          }}
          onFocus={() => setOpen(true)}
          onClick={() => setOpen(true)}
          onKeyDown={onKeyDown}
          style={{ flex: 1, minWidth: 110, height: 28, border: 'none', outline: 'none', background: 'transparent', fontSize: 13, color: '#37352f' }}
        />
      </div>
      {open && (
        <div
          onMouseDown={(e) => e.preventDefault()}
          style={{
            ...(floating
              ? { position: 'absolute', left: 0, right: 0, top: '100%', marginTop: 4, zIndex: 30, boxShadow: '0 8px 24px rgba(0,0,0,0.16)' }
              : { marginTop: 6 }),
            maxHeight: 220,
            overflowY: 'auto',
            padding: 4,
            background: '#fff',
            border: '1px solid #eae8e2',
            borderRadius: 8,
          }}
        >
          {options.map((option, i) => (
            <button
              key={option.key}
              type="button"
              tabIndex={-1}
              className="tap"
              onClick={() => pick(option.name)}
              onMouseEnter={() => setActive(i)}
              style={{ display: 'flex', width: '100%', alignItems: 'center', justifyContent: 'space-between', gap: 8, minHeight: 32, padding: '0 10px', border: 'none', borderRadius: 6, background: i === highlighted ? '#f2f8fd' : 'transparent', color: '#37352f', fontSize: 13, textAlign: 'left', cursor: 'pointer' }}
            >
              <span>{option.label}</span>
              {option.count !== undefined && <span style={{ color: '#a3a099' }}>{option.count}</span>}
            </button>
          ))}
          {options.length === 0 && (
            <div style={{ padding: '8px 10px', fontSize: 13, color: '#8a8780' }}>
              {allowCreate ? 'Type a name to create a tag' : 'No matching tag'}
            </div>
          )}
        </div>
      )}
    </div>
  )
}
