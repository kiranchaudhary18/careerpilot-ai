import type { Metadata } from "next";
import { CareerJourneySection } from "@/components/landing/CareerJourneySection";
import { FeatureBentoSection } from "@/components/landing/FeatureBentoSection";
import { FinalCtaSection } from "@/components/landing/FinalCtaSection";
import { HeroSection } from "@/components/landing/HeroSection";
import { HomepageMotionWrapper } from "@/components/landing/HomepageMotionWrapper";
import { HowItWorksSection } from "@/components/landing/HowItWorksSection";
import { InteractiveRoadmapSection } from "@/components/landing/InteractiveRoadmapSection";
import { InterviewShowcaseSection } from "@/components/landing/InterviewShowcaseSection";
import { LandingFooter } from "@/components/landing/LandingFooter";
import { LandingNavbar } from "@/components/landing/LandingNavbar";

export const metadata: Metadata = {
  title: "CareerPilot AI — Your Potential. Our Intelligence. Your Next Move.",
  description:
    "From resume analysis and live job matching to voice-led AI interviews and personalized career roadmaps, build a smarter path forward with CareerPilot AI.",
};

export default function LandingPage() {
  return (
    <HomepageMotionWrapper>
      <div className="min-h-screen bg-cream text-olive">
        <LandingNavbar />
        <main>
          <HeroSection />
          <CareerJourneySection />
          <FeatureBentoSection />
          <InterviewShowcaseSection />
          <InteractiveRoadmapSection />
          <HowItWorksSection />
          <FinalCtaSection />
        </main>
        <LandingFooter />
      </div>
    </HomepageMotionWrapper>
  );
}
