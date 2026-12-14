import Editor, { loader } from '@monaco-editor/react'
import * as monaco from 'monaco-editor/editor/editor.api'
import 'monaco-editor/languages/definitions/cpp/register'
import 'monaco-editor/languages/definitions/python/register'
import EditorWorker from 'monaco-editor/editor/editor.worker?worker'
import type { Language } from '../api/contracts'

globalThis.MonacoEnvironment = { getWorker: () => new EditorWorker() }
loader.config({ monaco })

export default function CodeEditor({ source, language, fontSize, update, submit, readonly }: {
  source: string; language: Language; fontSize: number; update: (value: string) => void;
  submit: () => void; readonly: boolean
}) {
  return <div className="editor-body">
    <Editor height="100%" theme="vs-dark" language={language} value={source}
      onChange={value => update(value ?? '')}
      onMount={(editor) => {
        // React handles Ctrl/Cmd+Enter on the containing editor element.
        editor.updateOptions({ ariaLabel: 'Source code' })
      }}
      options={{ fontSize, readOnly: readonly, automaticLayout: true, minimap: { enabled: false },
        scrollBeyondLastLine: false, padding: { top: 14 }, tabSize: 4, quickSuggestions: false,
        wordWrap: 'on', accessibilitySupport: 'auto', ariaLabel: 'Source code' }}
      loading={<div className="editor-loading" role="status">Loading code editor…</div>}
      wrapperProps={{ onKeyDown: (event: React.KeyboardEvent) => {
        if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
          event.preventDefault(); submit()
        }
      } }} />
  </div>
}
