export type EmploymentType = "Full-time" | "Contract" | "Part-time" | "Internship";

export type ExperienceLevel = "Entry" | "Mid-Level" | "Senior" | "Lead";

export interface JobListing {
  id: string;
  title: string;
  company: string;
  companyInitials: string;
  companyIndustry: string;
  location: string;
  workMode: "Remote" | "Hybrid" | "On-site";
  experience: string;
  experienceLevel: ExperienceLevel;
  employmentType: EmploymentType;
  salaryRange: string;
  salaryMinK: number;
  salaryMaxK: number;
  matchPercentage: number;
  postedDate: string;
  postedDaysAgo: number;
  description: string;
  responsibilities: string[];
  requiredSkills: string[];
  preferredSkills: string[];
  matchingSkills: string[];
  missingSkills: string[];
  experienceComparison: {
    requiredYears: string;
    candidateYears: string;
    status: "Strong Match" | "Close Match" | "Stretch Role";
    summary: string;
  };
  recommendations: string[];
}

export interface ActivityItem {
  id: string;
  title: string;
  description: string;
  timestamp: string;
  type: "resume" | "job" | "interview" | "assistant";
}

export interface SkillMetric {
  name: string;
  score: number;
  status: "Strong" | "Moderate" | "Gap";
}

export interface InterviewQuestion {
  id: string;
  category: InterviewCategory;
  role: string;
  experienceLevel: string;
  difficulty: InterviewDifficulty;
  prompt: string;
  keyFocus: string[];
  sampleChecklist: string[];
}

export type InterviewCategory =
  | "Technical Interview"
  | "HR Interview"
  | "Behavioral Interview"
  | "Coding Interview";

export type InterviewDifficulty = "Foundational" | "Intermediate" | "Advanced";

export interface PracticeSession {
  id: string;
  role: string;
  category: InterviewCategory;
  difficulty: InterviewDifficulty;
  date: string;
  questionsCompleted: number;
  totalQuestions: number;
  status: "Completed" | "In Progress";
}

export interface ChatMessage {
  id: string;
  role: "assistant" | "user";
  content: string;
  timestamp: string;
  isSystemNotice?: boolean;
}

export interface ChatConversation {
  id: string;
  title: string;
  updatedAt: string;
  messages: ChatMessage[];
}

export interface UserProfile {
  fullName: string;
  firstName: string;
  email: string;
  roleTitle: string;
  location: string;
  yearsExperience: string;
  targetRoles: string;
  preferredWorkMode: "Remote" | "Hybrid" | "On-site";
  salaryExpectation: string;
  skills: string;
  bio: string;
  initials: string;
}
