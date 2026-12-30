import type {
  ActivityItem,
  ChatConversation,
  InterviewQuestion,
  JobListing,
  PracticeSession,
  SkillMetric,
  UserProfile,
} from "@/types";

export const SAMPLE_USER: UserProfile = {
  fullName: "Alex Morgan",
  firstName: "Alex",
  email: "alex.morgan@example.com",
  roleTitle: "Frontend Software Engineer",
  location: "San Francisco, CA",
  yearsExperience: "4 years",
  targetRoles: "Senior Frontend Engineer, Full-Stack Product Engineer",
  preferredWorkMode: "Hybrid",
  salaryExpectation: "$135,000 - $165,000",
  skills:
    "React, TypeScript, Next.js, Tailwind CSS, Node.js, REST APIs, Git, Testing Library, Performance Optimization",
  bio: "Product-focused software engineer with 4 years of experience building scalable web applications, design systems, and data-rich user interfaces.",
  initials: "AM",
};

export const DASHBOARD_OVERVIEW_STATS = [
  {
    id: "resume-score",
    label: "Resume Score",
    value: "82/100",
    change: "+6 pts",
    changeLabel: "vs previous draft (sample)",
    tone: "lime" as const,
  },
  {
    id: "job-matches",
    label: "Job Matches",
    value: "24",
    change: "+5 new",
    changeLabel: "this week (sample)",
    tone: "neutral" as const,
  },
  {
    id: "skills-matched",
    label: "Skills Matched",
    value: "78%",
    change: "+4%",
    changeLabel: "across target roles (sample)",
    tone: "neutral" as const,
  },
  {
    id: "interviews-prepared",
    label: "Interviews Prepared",
    value: "12",
    change: "3 active",
    changeLabel: "practice tracks (sample)",
    tone: "neutral" as const,
  },
];

export const JOB_MATCH_CHART_DATA = [
  { role: "Frontend Eng", match: 91, openings: 9 },
  { role: "Full-Stack", match: 84, openings: 7 },
  { role: "UI Engineer", match: 88, openings: 4 },
  { role: "Product Eng", match: 76, openings: 3 },
  { role: "Design Sys", match: 72, openings: 1 },
];

export const TECHNICAL_SKILLS: SkillMetric[] = [
  { name: "React & Next.js", score: 92, status: "Strong" },
  { name: "TypeScript", score: 88, status: "Strong" },
  { name: "Tailwind CSS & UI Systems", score: 86, status: "Strong" },
  { name: "REST & API Integration", score: 79, status: "Moderate" },
];

export const SOFT_SKILLS: SkillMetric[] = [
  { name: "Cross-Functional Collaboration", score: 87, status: "Strong" },
  { name: "Technical Communication", score: 82, status: "Strong" },
  { name: "Product Ownership", score: 76, status: "Moderate" },
  { name: "Mentorship & Code Reviews", score: 71, status: "Moderate" },
];

export const MISSING_SKILLS: SkillMetric[] = [
  { name: "GraphQL Federation", score: 28, status: "Gap" },
  { name: "Automated E2E (Playwright)", score: 35, status: "Gap" },
  { name: "Cloud Deployment (AWS/Docker)", score: 42, status: "Gap" },
];

export const SAMPLE_ACTIVITIES: ActivityItem[] = [
  {
    id: "act-1",
    title: "Resume draft reviewed",
    description: "Alex_Morgan_Resume_2026.pdf scored 82/100 in sample preview.",
    timestamp: "2 hours ago",
    type: "resume",
  },
  {
    id: "act-2",
    title: "New high-match role found",
    description: "Senior Frontend Engineer at Northstar Cloud (92% sample match).",
    timestamp: "5 hours ago",
    type: "job",
  },
  {
    id: "act-3",
    title: "Completed behavioral session",
    description: "Practiced 4 leadership and conflict-resolution questions.",
    timestamp: "Yesterday",
    type: "interview",
  },
  {
    id: "act-4",
    title: "Saved learning prompt",
    description: "Drafted a 6-week Playwright & GraphQL study checklist.",
    timestamp: "2 days ago",
    type: "assistant",
  },
];

export const SAMPLE_RESUME_ANALYSIS = {
  fileName: "Alex_Morgan_Resume_2026.pdf",
  lastUpdated: "Sample preview data",
  overallScore: 82,
  breakdown: [
    { label: "ATS Compatibility", score: 88, note: "Clear headings and standard section labels" },
    { label: "Formatting", score: 85, note: "Clean hierarchy; keep bullet lengths consistent" },
    { label: "Skills Coverage", score: 79, note: "Strong React stack; missing testing & cloud keywords" },
    { label: "Experience Impact", score: 76, note: "Add measurable outcomes to 3 older bullets" },
  ],
  extractedInfo: {
    name: "Alex Morgan",
    email: "alex.morgan@example.com",
    phone: "+1 (415) 555-0148",
    location: "San Francisco, CA",
    linkedin: "linkedin.com/in/alex-morgan-sample",
    education: [
      {
        degree: "B.S. in Computer Science",
        school: "University of California, Davis",
        period: "2018 – 2022",
      },
    ],
    experience: [
      {
        role: "Frontend Software Engineer",
        company: "Meridian Digital",
        period: "2024 – Present",
        highlights: [
          "Led migration of customer portal from legacy SPA to Next.js App Router, reducing initial load time by 34%.",
          "Built 28 accessible component primitives shared across 4 product squads.",
        ],
      },
      {
        role: "Junior Web Developer",
        company: "Harborview Labs",
        period: "2022 – 2024",
        highlights: [
          "Developed responsive reporting dashboards using React, TypeScript, and REST APIs.",
          "Collaborated with design and QA teams to ship bi-weekly product releases.",
        ],
      },
    ],
    projects: [
      {
        name: "Design Token Sync CLI",
        stack: "TypeScript, Node.js, CSS Variables",
        summary: "Automated theme variable exports between design specs and web repositories.",
      },
      {
        name: "Job Tracker Workspace",
        stack: "Next.js, Tailwind CSS",
        summary: "Personal Kanban workflow to organize applications, notes, and interview prep.",
      },
    ],
    skills: [
      "React",
      "Next.js",
      "TypeScript",
      "JavaScript (ES2022)",
      "Tailwind CSS",
      "HTML5 / CSS3",
      "REST APIs",
      "Node.js",
      "Git & GitHub",
      "Jest",
      "React Testing Library",
      "Web Accessibility (WCAG)",
    ],
  },
  missingKeywords: [
    "Playwright",
    "GraphQL",
    "CI/CD",
    "Core Web Vitals",
    "Docker",
    "Storybook",
    "Performance Profiling",
  ],
  weakBullets: [
    {
      original: "Worked with designers to improve the dashboard interface.",
      suggestion:
        "Partnered with product design to rebuild 6 analytics views, raising task completion by 18%.",
    },
    {
      original: "Responsible for fixing frontend bugs and maintaining code.",
      suggestion:
        "Resolved 40+ high-priority UI defects and introduced strict TypeScript checks, cutting regressions by 25%.",
    },
  ],
  recommendations: [
    "Quantify business impact (latency, conversion, or adoption) on at least 70% of experience bullets.",
    "Include an explicit testing subsection mentioning unit, integration, and E2E tools you have used.",
    "Mirror target job terminology such as Core Web Vitals, accessibility audits, and CI/CD pipelines.",
  ],
};

export const SAMPLE_JOBS: JobListing[] = [
  {
    id: "job-northstar-frontend",
    title: "Senior Frontend Engineer",
    company: "Northstar Cloud",
    companyInitials: "NC",
    companyIndustry: "Cloud Infrastructure SaaS",
    location: "San Francisco, CA",
    workMode: "Hybrid",
    experience: "4+ years",
    experienceLevel: "Senior",
    employmentType: "Full-time",
    salaryRange: "$150k – $180k",
    salaryMinK: 150,
    salaryMaxK: 180,
    matchPercentage: 92,
    postedDate: "2 days ago",
    postedDaysAgo: 2,
    description:
      "Northstar Cloud is looking for a Senior Frontend Engineer to shape our customer-facing observability console. You will partner closely with product designers and backend engineers to build fast, reliable, and accessible data workflows.",
    responsibilities: [
      "Architect reusable React and Next.js features for our multi-tenant SaaS dashboard.",
      "Maintain high frontend performance across complex data tables and charts.",
      "Collaborate with design to evolve our internal component system and accessibility standards.",
      "Mentor engineers through thoughtful code reviews and architectural RFCs.",
    ],
    requiredSkills: [
      "React",
      "Next.js",
      "TypeScript",
      "Tailwind CSS",
      "REST APIs",
      "Performance Optimization",
    ],
    preferredSkills: ["Playwright", "GraphQL", "Storybook", "Core Web Vitals"],
    matchingSkills: ["React", "Next.js", "TypeScript", "Tailwind CSS", "REST APIs"],
    missingSkills: ["Playwright", "GraphQL"],
    experienceComparison: {
      requiredYears: "4+ years",
      candidateYears: "4 years",
      status: "Strong Match",
      summary:
        "Your experience level aligns directly with the role requirement, with strong overlap in Next.js migrations and component systems.",
    },
    recommendations: [
      "Highlight measurable performance improvements from your Next.js App Router migration.",
      "Add any exposure to E2E testing frameworks or GraphQL queries before applying.",
      "Prepare a concise walkthrough of a design system component you authored.",
    ],
  },
  {
    id: "job-veridian-ui",
    title: "UI Platform Engineer",
    company: "Veridian Health",
    companyInitials: "VH",
    companyIndustry: "Healthcare Technology",
    location: "Remote, US",
    workMode: "Remote",
    experience: "3–5 years",
    experienceLevel: "Mid-Level",
    employmentType: "Full-time",
    salaryRange: "$135k – $160k",
    salaryMinK: 135,
    salaryMaxK: 160,
    matchPercentage: 88,
    postedDate: "3 days ago",
    postedDaysAgo: 3,
    description:
      "Join Veridian Health's platform experience team to build accessible clinical software used daily by care coordinators. Focus heavily on WCAG compliance, predictable state management, and clean visual hierarchy.",
    responsibilities: [
      "Deliver WCAG 2.1 AA compliant components across our patient workflow suite.",
      "Document usage guidelines and maintain component test suites.",
      "Work directly with clinicians and designers to streamline complex forms.",
    ],
    requiredSkills: [
      "React",
      "TypeScript",
      "Web Accessibility (WCAG)",
      "Tailwind CSS",
      "Testing Library",
    ],
    preferredSkills: ["Storybook", "Figma Tokens", "Playwright"],
    matchingSkills: [
      "React",
      "TypeScript",
      "Web Accessibility (WCAG)",
      "Tailwind CSS",
    ],
    missingSkills: ["Storybook"],
    experienceComparison: {
      requiredYears: "3–5 years",
      candidateYears: "4 years",
      status: "Strong Match",
      summary:
        "Right in the center of the desired experience band, backed by your design system and accessibility background.",
    },
    recommendations: [
      "Emphasize your Design Token Sync CLI project to stand out on UI platform skills.",
      "Be ready to discuss keyboard navigation and screen-reader testing workflows.",
    ],
  },
  {
    id: "job-kestrel-fullstack",
    title: "Full-Stack Product Engineer",
    company: "Kestrel Finance",
    companyInitials: "KF",
    companyIndustry: "B2B FinTech",
    location: "New York, NY",
    workMode: "Hybrid",
    experience: "3+ years",
    experienceLevel: "Mid-Level",
    employmentType: "Full-time",
    salaryRange: "$140k – $170k",
    salaryMinK: 140,
    salaryMaxK: 170,
    matchPercentage: 84,
    postedDate: "5 days ago",
    postedDaysAgo: 5,
    description:
      "Kestrel Finance builds treasury and cash-flow tools for modern finance teams. We need a product-minded full-stack engineer who cares equally about crisp React UIs and clean API contracts.",
    responsibilities: [
      "Build end-to-end features spanning Next.js UIs and Node.js / REST backend endpoints.",
      "Optimize dashboard responsiveness for large financial datasets.",
      "Own feature rollout, telemetry, and iterative product refinement.",
    ],
    requiredSkills: ["React", "Next.js", "TypeScript", "Node.js", "REST APIs"],
    preferredSkills: ["PostgreSQL", "Docker", "AWS"],
    matchingSkills: ["React", "Next.js", "TypeScript", "Node.js", "REST APIs"],
    missingSkills: ["Docker", "AWS"],
    experienceComparison: {
      requiredYears: "3+ years",
      candidateYears: "4 years",
      status: "Strong Match",
      summary:
        "Strong frontend and API fundamentals; adding cloud deployment examples would strengthen your candidacy.",
    },
    recommendations: [
      "Clarify your experience owning API integration contracts and error states.",
      "Review containerization basics if asked about production deployment workflows.",
    ],
  },
  {
    id: "job-foundry-design-systems",
    title: "Frontend Engineer – Design Systems",
    company: "Foundry Workspace",
    companyInitials: "FW",
    companyIndustry: "Collaboration Software",
    location: "Austin, TX",
    workMode: "Hybrid",
    experience: "4–6 years",
    experienceLevel: "Senior",
    employmentType: "Full-time",
    salaryRange: "$145k – $175k",
    salaryMinK: 145,
    salaryMaxK: 175,
    matchPercentage: 81,
    postedDate: "1 week ago",
    postedDaysAgo: 7,
    description:
      "Help scale Foundry's multi-brand design system powering web and desktop collaboration tools. You will craft foundational primitives, token pipelines, and developer documentation.",
    responsibilities: [
      "Maintain accessible, zero-runtime-overhead React component libraries.",
      "Automate design token syncing across Figma and GitHub repositories.",
      "Run office hours and review contributions from product squads.",
    ],
    requiredSkills: [
      "TypeScript",
      "React",
      "Tailwind CSS",
      "Web Accessibility (WCAG)",
      "Storybook",
    ],
    preferredSkills: ["CSS Variables", "Rollup / Vite", "Playwright"],
    matchingSkills: ["TypeScript", "React", "Tailwind CSS", "Web Accessibility (WCAG)"],
    missingSkills: ["Storybook", "Playwright"],
    experienceComparison: {
      requiredYears: "4–6 years",
      candidateYears: "4 years",
      status: "Close Match",
      summary:
        "You meet the entry threshold for this role and have directly relevant token-sync project experience.",
    },
    recommendations: [
      "Lead with your 28-component library experience and Design Token Sync CLI.",
      "Outline how you handle visual regression testing and component versioning.",
    ],
  },
  {
    id: "job-cobalt-contract",
    title: "React / Next.js Consultant",
    company: "Cobalt Analytics",
    companyInitials: "CA",
    companyIndustry: "Data & BI",
    location: "Remote, US",
    workMode: "Remote",
    experience: "3+ years",
    experienceLevel: "Mid-Level",
    employmentType: "Contract",
    salaryRange: "$110k – $135k",
    salaryMinK: 110,
    salaryMaxK: 135,
    matchPercentage: 79,
    postedDate: "4 days ago",
    postedDaysAgo: 4,
    description:
      "6-month contract engagement to modernize Cobalt's executive reporting portal using Next.js App Router, TypeScript, and modern charting libraries.",
    responsibilities: [
      "Refactor legacy reporting pages into clean modular Server and Client Components.",
      "Implement responsive layouts and export-friendly analytics cards.",
      "Deliver clean handoff documentation for the internal engineering team.",
    ],
    requiredSkills: ["React", "Next.js", "TypeScript", "REST APIs"],
    preferredSkills: ["Recharts", "CI/CD", "Core Web Vitals"],
    matchingSkills: ["React", "Next.js", "TypeScript", "REST APIs"],
    missingSkills: ["CI/CD", "Core Web Vitals"],
    experienceComparison: {
      requiredYears: "3+ years",
      candidateYears: "4 years",
      status: "Strong Match",
      summary:
        "Direct overlap with your Next.js App Router migration and dashboard reporting history.",
    },
    recommendations: [
      "Share examples of legacy-to-Next.js migration milestones and handoff docs.",
    ],
  },
  {
    id: "job-atlas-lead",
    title: "Lead Frontend Architect",
    company: "Atlas Logistics",
    companyInitials: "AL",
    companyIndustry: "Supply Chain Tech",
    location: "Seattle, WA",
    workMode: "On-site",
    experience: "6+ years",
    experienceLevel: "Lead",
    employmentType: "Full-time",
    salaryRange: "$175k – $210k",
    salaryMinK: 175,
    salaryMaxK: 210,
    matchPercentage: 68,
    postedDate: "1 week ago",
    postedDaysAgo: 8,
    description:
      "Own frontend architecture strategy across 3 logistics applications, mentoring senior engineers and driving reliability, GraphQL adoption, and AWS edge deployment.",
    responsibilities: [
      "Define frontend engineering standards, testing strategy, and release tooling.",
      "Lead GraphQL schema collaboration with backend platform teams.",
      "Coach engineers across 3 squads on performance and maintainability.",
    ],
    requiredSkills: [
      "React",
      "TypeScript",
      "GraphQL",
      "AWS",
      "Playwright",
      "Architecture",
    ],
    preferredSkills: ["Docker", "Micro-frontends", "CI/CD"],
    matchingSkills: ["React", "TypeScript"],
    missingSkills: ["GraphQL", "AWS", "Playwright", "Docker"],
    experienceComparison: {
      requiredYears: "6+ years",
      candidateYears: "4 years",
      status: "Stretch Role",
      summary:
        "This role targets 6+ years and broad infrastructure leadership. Strong long-term target as you close GraphQL and AWS gaps.",
    },
    recommendations: [
      "Consider building depth in GraphQL federation and cloud CI/CD before targeting Lead roles.",
      "Use this job description to guide your 6-month technical learning roadmap.",
    ],
  },
];

export const INTERVIEW_QUESTIONS: InterviewQuestion[] = [
  {
    id: "q-tech-1",
    category: "Technical Interview",
    role: "Senior Frontend Engineer",
    experienceLevel: "Mid–Senior",
    difficulty: "Intermediate",
    prompt:
      "How do you decide whether a component in Next.js App Router should be a Server Component or a Client Component? Walk through a real trade-off you have made.",
    keyFocus: ["Bundle size impact", "Data fetching locality", "Interactivity boundaries"],
    sampleChecklist: [
      "Clearly explain that Server Components avoid shipping component JS to the browser.",
      "Identify browser-only APIs, event handlers, and local state as Client Component triggers.",
      "Describe pushing 'use client' down to the smallest interactive leaf node.",
    ],
  },
  {
    id: "q-tech-2",
    category: "Technical Interview",
    role: "Frontend Software Engineer",
    experienceLevel: "Senior",
    difficulty: "Advanced",
    prompt:
      "A SaaS dashboard with 1,000+ table rows and live filter controls feels sluggish during typing. How would you diagnose and optimize it systematically?",
    keyFocus: ["Profiling first", "Rendering efficiency", "Virtualization & debouncing"],
    sampleChecklist: [
      "Start by measuring with React DevTools Profiler and browser Performance tab.",
      "Separate high-frequency input state from expensive table filtering (memoization or transitions).",
      "Mention row virtualization or server-side pagination for large datasets.",
    ],
  },
  {
    id: "q-beh-1",
    category: "Behavioral Interview",
    role: "Senior Frontend Engineer",
    experienceLevel: "Mid–Senior",
    difficulty: "Intermediate",
    prompt:
      "Tell me about a time you disagreed with a product designer or backend engineer on an implementation approach. How did you reach alignment?",
    keyFocus: ["STAR structure", "Empathy & trade-offs", "Measurable outcome"],
    sampleChecklist: [
      "Frame the context and competing constraints neutrally without blaming teammates.",
      "Share concrete evidence (user impact, performance metric, or timeline) used to align.",
      "Conclude with the outcome and what you learned for future collaboration.",
    ],
  },
  {
    id: "q-hr-1",
    category: "HR Interview",
    role: "Full-Stack Product Engineer",
    experienceLevel: "All Levels",
    difficulty: "Foundational",
    prompt:
      "What motivates you most about this next chapter in your career, and what kind of engineering culture helps you do your best work?",
    keyFocus: ["Career trajectory", "Role alignment", "Culture & autonomy"],
    sampleChecklist: [
      "Connect your past accomplishments to the scope of roles you are targeting.",
      "Articulate specific working habits such as clear goals, feedback, and user focus.",
      "Keep tone grounded, concise, and tailored to SaaS product teams.",
    ],
  },
  {
    id: "q-code-1",
    category: "Coding Interview",
    role: "Frontend Software Engineer",
    experienceLevel: "Mid–Senior",
    difficulty: "Intermediate",
    prompt:
      "Design and describe a reusable `debounce(fn, delay)` utility in TypeScript with proper generic typing and cleanup cancellation support for React search inputs.",
    keyFocus: ["TypeScript generics", "Timer lifecycle", "Edge cases & cleanup"],
    sampleChecklist: [
      "Preserve argument types using `Parameters<T>` or generic tuple parameters.",
      "Clear pending timeout before scheduling a new one and expose a `.cancel()` method.",
      "Discuss aborting stale network requests in tandem with debouncing.",
    ],
  },
];

export const SAMPLE_PRACTICE_SESSIONS: PracticeSession[] = [
  {
    id: "sess-1",
    role: "Senior Frontend Engineer",
    category: "Technical Interview",
    difficulty: "Intermediate",
    date: "Yesterday",
    questionsCompleted: 5,
    totalQuestions: 5,
    status: "Completed",
  },
  {
    id: "sess-2",
    role: "Frontend Software Engineer",
    category: "Behavioral Interview",
    difficulty: "Intermediate",
    date: "3 days ago",
    questionsCompleted: 4,
    totalQuestions: 4,
    status: "Completed",
  },
  {
    id: "sess-3",
    role: "Full-Stack Product Engineer",
    category: "Coding Interview",
    difficulty: "Advanced",
    date: "1 week ago",
    questionsCompleted: 2,
    totalQuestions: 4,
    status: "In Progress",
  },
];

export const SUGGESTED_ASSISTANT_PROMPTS = [
  "Analyze my resume.",
  "Find my skill gaps.",
  "Recommend jobs for me.",
  "Prepare me for a React interview.",
  "Create my learning roadmap.",
];

export const INITIAL_CONVERSATIONS: ChatConversation[] = [
  {
    id: "conv-1",
    title: "Frontend Resume Feedback",
    updatedAt: "Today",
    messages: [
      {
        id: "m-1",
        role: "assistant",
        content:
          "Welcome to your CareerPilot AI Assistant workspace. This chat interface is designed for upcoming AI backend integration. You can compose messages, explore suggested prompts, and manage conversation threads locally right now.",
        timestamp: "10:15 AM",
        isSystemNotice: true,
      },
      {
        id: "m-2",
        role: "user",
        content: "Analyze my resume.",
        timestamp: "10:16 AM",
      },
      {
        id: "m-3",
        role: "assistant",
        content:
          "Live AI analysis is not connected yet in this frontend-only phase. Once the backend LLM service is integrated, this thread will return structured ATS feedback, weak-bullet rewrites, and role-specific keyword suggestions based on your uploaded resume.",
        timestamp: "10:16 AM",
        isSystemNotice: true,
      },
    ],
  },
  {
    id: "conv-2",
    title: "Playwright & GraphQL Roadmap",
    updatedAt: "2 days ago",
    messages: [
      {
        id: "m-4",
        role: "assistant",
        content:
          "This sample conversation thread shows how personalized learning roadmaps will appear once AI orchestration is enabled.",
        timestamp: "Dec 26",
        isSystemNotice: true,
      },
    ],
  },
  {
    id: "conv-3",
    title: "React Interview Prep Notes",
    updatedAt: "1 week ago",
    messages: [
      {
        id: "m-5",
        role: "assistant",
        content:
          "Placeholder thread for saved interview preparation notes and follow-up drills.",
        timestamp: "Dec 21",
        isSystemNotice: true,
      },
    ],
  },
];
