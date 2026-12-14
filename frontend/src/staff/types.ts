import type { AssignmentDetails, PublicExample, Submission, Verdict } from '../api/contracts'
export interface Member {
  id: string
  student_id: string
  student_name: string
  student_email: string
  student_is_active: boolean
  enrolled_at: string
}
export interface Gate {
  enabled: boolean
  operator_enabled: boolean
  effective: boolean
}
export interface TestCase extends PublicExample {
  id: string
  visibility: 'public' | 'hidden'
}
export interface Reference {
  id: string
  source_code: string
  validation_status: 'pending' | 'passed' | 'failed'
  validated_at: string | null
}
export interface Version extends AssignmentDetails {
  configuration_generation: number
  test_cases: TestCase[]
  references: Reference[]
}
export interface Validation {
  configuration_generation: number
  references: {
    reference_id: string
    validation_status: string
    cases: { position: number; status: string }[]
  }[]
}
export interface StaffSubmission extends Submission {
  student_id: string
}
export interface StaffResults extends StaffSubmission {
  cases: (PublicExample & { visibility: 'public' | 'hidden'; verdict: Verdict })[]
}
