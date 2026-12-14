export type Role = 'student' | 'teacher' | 'admin'
export type Language = 'python' | 'c'
export interface User {
  id: string; full_name: string; email: string; role: Role
  is_active: boolean; must_change_password: boolean
}
export interface Classroom {
  id: string; name: string; subject: string; description: string | null
  semester: string; academic_year: number; archived_at: string | null
}
export interface Assignment {
  id: string; classroom_id: string; version_id: string; number: number; title: string
  language: Language; difficulty: 'beginner' | 'intermediate' | 'advanced'
  status: 'published' | 'archived' | 'draft'
  deadline: string | null; published_at: string | null; archived_at: string | null
}
export interface PublicExample { position: number; input: string; expected_output: string }
export interface AssignmentDetails extends Assignment {
  description: string; learning_objectives: string; input_format: string; output_format: string
  constraints: string; starter_code: string | null; tags: string[]; public_examples: PublicExample[]
}
export type Verdict = 'passed' | 'wrong_answer' | 'compile_error' | 'runtime_error' | 'timeout' | 'memory_limit'
export interface Submission {
  id: string; assignment_id: string; version_id: string; language: Language
  status: 'queued' | 'running' | 'completed' | 'failed'; created_at: string; completed_at: string | null
  verdict: Verdict | null; score: number | null; passed_tests: number | null; failed_tests: number | null
  failure_code: 'grading_unavailable' | null
}
export interface SubmissionResults extends Submission { cases: (PublicExample & { verdict: Verdict })[] }
export interface Diagnostic {
  status: 'processing' | 'available' | 'fallback' | 'unavailable'; category: string | null; advisory: boolean
}
export interface Hint extends Diagnostic {
  level: number; message: string | null; next_hint_available: boolean
  evidence: { input: string; expected_output: string } | null
}
