#!/usr/bin/env python3
"""
Synthetic HR Recognition Data Generator — Enhanced v2
Generates realistic, multi-category award CSVs and pre-annotated CSVs.



Improvements over v1:
  - 12+ message templates per category (varied length, tone, perspective)
  - Quantified impacts ($X saved, Y% improvement, Z hours reduced)
  - Multi-category awards: 35% of records have a secondary category
  - Power-law award distribution (star employees receive 5-8x more awards)
  - Realistic seasonality: Q4 peaks, year-end spikes, quiet Jan-Feb
  - Peer, manager, and cross-functional nomination perspectives
  - Blended cross-category messages that reflect real complexity

Outputs (in tests/data/):
  - awards_small.csv         (500 records)
  - awards_medium.csv        (5,000 records)
  - awards_large.csv         (20,000 records)
  - annotated_small.csv      (500 annotated records — ready for Analytics Dashboard)
  - annotated_medium.csv     (5,000 annotated records)
  - sample_taxonomy.json     (taxonomy JSON for annotation testing)
"""

import random
import json
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

random.seed(42)
np.random.seed(42)

OUT_DIR = Path(__file__).parent / "data"
OUT_DIR.mkdir(exist_ok=True)

# ── Org structure ─────────────────────────────────────────────────────────────
BUSINESS_UNITS = [
    "Engineering", "Sales & Marketing", "People & Culture",
    "Finance & Strategy", "Operations", "Customer Success",
    "Legal & Compliance", "Product & Design",
]

DEPARTMENTS = {
    "Engineering":          ["Backend Engineering", "Frontend Engineering", "Data Engineering",
                             "DevOps & Infrastructure", "Security Engineering", "QA & Testing"],
    "Sales & Marketing":    ["Enterprise Sales", "SMB Sales", "Digital Marketing",
                             "Brand & Communications", "Revenue Operations"],
    "People & Culture":     ["Talent Acquisition", "HR Business Partners", "L&D",
                             "Total Rewards", "Employee Experience"],
    "Finance & Strategy":   ["FP&A", "Accounting", "Corporate Strategy", "Investor Relations"],
    "Operations":           ["Supply Chain", "Procurement", "Facilities", "Business Operations"],
    "Customer Success":     ["Customer Onboarding", "Account Management",
                             "Technical Support", "Customer Insights"],
    "Legal & Compliance":   ["Legal Counsel", "Regulatory Affairs", "Risk & Compliance"],
    "Product & Design":     ["Product Management", "UX Research", "UI Design", "Product Analytics"],
}

JOB_TITLES = {
    "Engineering":          ["Software Engineer", "Senior Software Engineer", "Staff Engineer",
                             "Principal Engineer", "Engineering Manager", "VP Engineering",
                             "Data Engineer", "ML Engineer", "Site Reliability Engineer"],
    "Sales & Marketing":    ["Account Executive", "Senior AE", "Sales Manager",
                             "Marketing Manager", "Content Strategist", "Demand Gen Manager",
                             "VP Sales", "SDR", "Field Marketing Manager"],
    "People & Culture":     ["HR Business Partner", "Recruiter", "Senior Recruiter",
                             "L&D Specialist", "Compensation Analyst", "People Operations Manager",
                             "Chief People Officer"],
    "Finance & Strategy":   ["Financial Analyst", "Senior Financial Analyst", "Controller",
                             "FP&A Manager", "CFO", "Strategy Manager"],
    "Operations":           ["Operations Analyst", "Supply Chain Manager", "Procurement Manager",
                             "Operations Director", "Facilities Manager"],
    "Customer Success":     ["Customer Success Manager", "Senior CSM", "Technical Support Engineer",
                             "Onboarding Specialist", "VP Customer Success"],
    "Legal & Compliance":   ["Legal Counsel", "Senior Counsel", "Compliance Officer",
                             "Risk Manager", "General Counsel"],
    "Product & Design":     ["Product Manager", "Senior PM", "Principal PM",
                             "UX Researcher", "UX Designer", "Head of Design", "VP Product"],
}

AWARD_REASONS = [
    "Above & Beyond", "Team Player", "Innovation", "Customer Focus",
    "Leadership", "Values Champion", "Problem Solver", "Mentor of the Month",
    "Project Excellence", "Going the Extra Mile", "Exceptional Delivery",
    "Culture Builder", "Client Champion", "Process Pioneer",
]

AWARD_TITLES = [
    "Spotlight Award", "Bravo Award", "Gold Star", "High Five",
    "Kudos", "Rising Star", "Champion Award", "Impact Award",
    "Excellence Award", "Team Hero", "Trailblazer Award",
    "Catalyst Award", "Cornerstone Award", "MVP Award",
]

PROJECTS = [
    "Q4 product launch", "Salesforce migration", "cloud infrastructure upgrade",
    "annual compliance review", "customer portal redesign", "Series B fundraise",
    "global ERP rollout", "data warehouse migration", "mobile app relaunch",
    "cost optimisation initiative", "new hire onboarding redesign",
    "cybersecurity audit", "pricing strategy overhaul", "API integration project",
    "platform re-architecture", "zero-downtime deployment initiative",
    "GDPR remediation project", "machine learning pipeline rollout",
    "international expansion programme", "revenue forecasting overhaul",
    "ISO 27001 certification", "self-service analytics rollout",
]

# ── Taxonomy ──────────────────────────────────────────────────────────────────
TAXONOMY = {
    "recognition_taxonomy": {
        "Collaboration & Teamwork": {
            "id": "A",
            "description": "Recognition for working effectively with others, supporting peers, and building team cohesion.",
            "subcategories": [
                {"id": "A1", "name": "Cross-functional Collaboration"},
                {"id": "A2", "name": "Peer Support & Mentoring"},
                {"id": "A3", "name": "Knowledge Sharing"},
                {"id": "A4", "name": "Team Morale Building"},
            ]
        },
        "Customer Impact": {
            "id": "B",
            "description": "Recognition for delivering exceptional value to customers and improving customer outcomes.",
            "subcategories": [
                {"id": "B1", "name": "Customer Problem Resolution"},
                {"id": "B2", "name": "Proactive Customer Engagement"},
                {"id": "B3", "name": "Customer Satisfaction Improvement"},
                {"id": "B4", "name": "Customer Retention"},
            ]
        },
        "Innovation & Problem Solving": {
            "id": "C",
            "description": "Recognition for creative thinking, process improvement, and tackling complex challenges.",
            "subcategories": [
                {"id": "C1", "name": "Process Improvement"},
                {"id": "C2", "name": "Creative Problem Solving"},
                {"id": "C3", "name": "New Idea Implementation"},
                {"id": "C4", "name": "Technical Innovation"},
            ]
        },
        "Leadership & Influence": {
            "id": "D",
            "description": "Recognition for guiding teams, making decisions under pressure, and inspiring others.",
            "subcategories": [
                {"id": "D1", "name": "Strategic Decision Making"},
                {"id": "D2", "name": "Team Development"},
                {"id": "D3", "name": "Change Management"},
                {"id": "D4", "name": "Executive Presence"},
            ]
        },
        "Execution & Delivery": {
            "id": "E",
            "description": "Recognition for delivering results on time, with quality, despite obstacles.",
            "subcategories": [
                {"id": "E1", "name": "On-time Delivery"},
                {"id": "E2", "name": "Quality of Work"},
                {"id": "E3", "name": "Deadline Management"},
                {"id": "E4", "name": "Reliability & Consistency"},
            ]
        },
        "Values & Culture": {
            "id": "F",
            "description": "Recognition for embodying company values, promoting culture, and ethical behaviour.",
            "subcategories": [
                {"id": "F1", "name": "Living Company Values"},
                {"id": "F2", "name": "Inclusion & Belonging"},
                {"id": "F3", "name": "Integrity & Trust"},
                {"id": "F4", "name": "Community Contribution"},
            ]
        },
        "Learning & Growth": {
            "id": "G",
            "description": "Recognition for continuous learning, upskilling, and supporting others' development.",
            "subcategories": [
                {"id": "G1", "name": "Personal Development"},
                {"id": "G2", "name": "Coaching Others"},
                {"id": "G3", "name": "Embracing Feedback"},
                {"id": "G4", "name": "Skill Expansion"},
            ]
        },
        "Operational Excellence": {
            "id": "H",
            "description": "Recognition for improving efficiency, reducing costs, and streamlining operations.",
            "subcategories": [
                {"id": "H1", "name": "Cost Reduction"},
                {"id": "H2", "name": "Process Efficiency"},
                {"id": "H3", "name": "Risk Mitigation"},
                {"id": "H4", "name": "Compliance & Governance"},
            ]
        },
    }
}

# ── Rich message templates ─────────────────────────────────────────────────────
# Each template has a "perspective" tag (peer | manager | cross-functional)
# and supports {name}, {project}, {dept1}, {dept2}, {metric1}, {metric2}

MESSAGE_TEMPLATES = {
    "Collaboration & Teamwork": [
        "{name} was the glue that held the {project} team together. When tensions rose between {dept1} and {dept2}, they facilitated a frank conversation that got everyone back on the same page within 24 hours.",
        "I've worked with a lot of people in my career, but {name}'s instinct for collaboration is exceptional. During the {project} crunch, they proactively reached out to every stakeholder, making sure no one was blocked — and it showed in the outcome.",
        "What sets {name} apart is how they make everyone feel like a valued contributor. On {project}, they ran daily stand-ups that were crisp, inclusive, and actually useful. People genuinely looked forward to them.",
        "{name} took on the unofficial role of 'connector' across {dept1} and {dept2} during our {project} initiative. They identified three misalignments early enough that we avoided costly rework. That kind of lateral thinking is rare.",
        "When a junior team member was struggling silently during the {project} sprint, {name} noticed before anyone else. They quietly offered support, paired with them for two afternoons, and by the end of the week that person was fully back on track.",
        "Watching {name} run a cross-functional retro after {project} was a lesson in facilitation. They created a safe space, drew out honest feedback from quieter voices, and turned it into a concrete action plan — all in 90 minutes.",
        "{name} mentored three graduate hires this quarter and all three have cited them as the reason they feel settled and confident. That's the kind of cultural investment that pays dividends for years.",
        "During the most stressful week of {project}, {name} somehow still found time to host a team lunch, send personal thank-you notes, and give a shout-out in the all-hands. They understand that morale is not a luxury — it's a multiplier.",
        "{name} shared a working framework they'd built on their own time with the entire {dept1} team. No fanfare, no agenda — just generosity. It's already saved us an estimated {metric1} hours of duplicated work.",
        "I asked {name} to join a difficult conversation with {dept2} that they weren't obliged to attend. Not only did they come, they helped us find common ground we'd been circling for weeks. That's what true partnership looks like.",
        "The knowledge-sharing sessions {name} set up this quarter have become a fixture of our team calendar. {metric1} engineers have attended, and the feedback has been overwhelmingly positive — people are solving problems faster because of them.",
        "{name} noticed that two teams were solving the same problem independently. Instead of ignoring it, they brought both groups together, facilitated a joint session, and helped us build one shared solution. Saved us weeks.",
    ],
    "Customer Impact": [
        "{name} received a distress call from our largest enterprise account at 11pm on a Friday. They didn't pass it on or wait until Monday — they stayed on the phone for two hours, escalated the right people, and had the client's environment restored before midnight. That's what commitment looks like.",
        "Our NPS score in the {dept1} segment jumped {metric1} points this quarter. A significant part of that improvement is directly attributable to the playbook {name} designed and rolled out for proactive client check-ins.",
        "{name} identified that a client was underutilising three core features of our platform. They put together a personalised enablement plan, ran four training sessions, and three months later that client expanded their contract by {metric1}%.",
        "When a competitor nearly poached one of our longest-standing clients, {name} personally flew to their headquarters, spent two days understanding their pain points, and came back with a customised solution that the client described as 'exactly what we needed.' Renewal signed.",
        "{name}'s handling of the {project} escalation was textbook excellent. They remained calm under significant pressure, set honest expectations, delivered on every commitment, and turned what could have been a lost account into a reference customer.",
        "Three clients independently mentioned {name} by name in their post-implementation surveys this quarter. One described them as 'the best vendor contact we've ever had.' That's not a coincidence — it's the result of consistent, thoughtful engagement.",
        "{name} redesigned our onboarding sequence for mid-market clients and reduced time-to-first-value from 21 days to {metric1} days. The business impact is significant, but what I appreciate most is that they tested it with real customers and iterated until it was right.",
        "During the {project} outage, {name} took personal ownership of client communication, sending proactive updates every 30 minutes so clients never had to chase us for information. We received multiple emails from clients praising how we handled it — entirely because of {name}.",
        "{name} created a customer feedback loop that didn't previously exist between our {dept1} and {dept2} teams. In the first quarter of operation, it surfaced {metric1} improvement opportunities that have already been actioned. Customers feel heard.",
        "I've watched {name} de-escalate three separate client situations this month that, in less capable hands, would have become churn events. Their combination of product knowledge, empathy, and clear communication is genuinely impressive.",
        "{name} ran a customer advisory board for the first time in our company's history. They recruited participants, designed the agenda, facilitated the session, and synthesised the output into a prioritised roadmap item list that product leadership has already acted on.",
        "{name} noticed that a key client had gone quiet — no complaints, but no engagement either. They reached out proactively, uncovered a frustration that had been festering for months, and resolved it before it became an issue. That's the kind of customer intuition that prevents churn.",
    ],
    "Innovation & Problem Solving": [
        "{name} noticed that our {project} pipeline had a silent inefficiency that nobody had flagged — because it only became obvious when you looked at the aggregate data. They dug into it on their own initiative, identified the root cause, and implemented a fix that cut processing time by {metric1}%.",
        "When we were stuck on a problem that had been on the backlog for six months, {name} suggested a completely different framing that unlocked the solution in two days. Sometimes the most valuable thing someone can do is ask a different question.",
        "{name} built an internal tool during a hackathon that was so well-received it's now a core part of our {dept1} workflow. What started as a side project is saving the team an estimated {metric1} hours per week.",
        "The solution {name} designed for our {project} integration challenge was elegant, maintainable, and extensible. They didn't just solve the immediate problem — they built something the team can build on for years.",
        "I want to call out {name}'s work on the {project} incident. Faced with a failure mode nobody had seen before, they stayed systematic and calm, identified the issue in record time, and wrote a post-mortem that has already prevented two recurrences.",
        "{name} proposed an entirely new approach to how we handle {project} that was met with scepticism at first. They prepared a rigorous proof-of-concept, addressed every concern raised, and ultimately convinced the team. That approach is now standard. They were right.",
        "What impressed me most about {name}'s work on {project} wasn't just the solution — it was the way they structured the problem. They broke down a complex, messy situation into clear components and tackled each one methodically. The team learned from watching them work.",
        "{name} created an automated testing framework from scratch that has caught {metric1} bugs before they reached production this quarter. The quality improvement is measurable and the time savings are real. This is what proactive innovation looks like.",
        "Faced with a {metric1}% increase in inbound volume and no additional headcount, {name} redesigned our intake process entirely. They eliminated {metric2} manual steps and reduced average handling time by a third. Creativity under constraint at its best.",
        "{name} spotted a pattern in our support tickets that pointed to a systemic product gap nobody had noticed. They documented it, quantified the impact, and presented it to the product team with enough evidence that it was immediately prioritised. That's the kind of thinking that connects the dots.",
        "During {project}, {name} challenged an assumption that had been baked into the plan for months. They were right to challenge it. By catching it when they did, we avoided an estimated {metric1} weeks of rework and a significant budget overrun.",
        "{name} introduced the team to a technique from an adjacent field that nobody had considered applying here. With a bit of adaptation, it turned out to be exactly what we needed for {project}. Curiosity and breadth of knowledge are underrated superpowers.",
    ],
    "Leadership & Influence": [
        "{name} took ownership of {project} at a moment when morale was low and the timeline was under threat. Within two weeks, they had rebuilt team confidence, re-sequenced the critical path, and negotiated a more realistic delivery window with stakeholders — all while keeping quality intact.",
        "I've watched {name} develop as a leader over the past 18 months and the growth is remarkable. They now consistently hold difficult conversations with composure, make decisions with appropriate speed, and create an environment where their team does their best work.",
        "When a key technical decision was stalling because of competing opinions, {name} stepped in, structured the debate, and drove the team to a well-reasoned decision within a day. We lost a week of indecision before they stepped up. We won't make that mistake again.",
        "{name} recently had to deliver very difficult news to a team that had worked hard on a project that was being de-prioritised. The way they handled it — with honesty, respect, and genuine care for how people felt — left the team feeling heard rather than demoralised.",
        "The quarterly review that {name} ran for the {dept1} team was one of the best I've ever attended. They built a narrative, asked hard questions, and held the team accountable without a trace of blame. People left motivated rather than defensive.",
        "{name} mentored two peers who have since been promoted. They don't hold talent — they develop it and then celebrate when it moves on. That kind of leadership creates a culture others want to be part of.",
        "During a period of significant organisational change, {name} was a visible, calming presence for their team. They communicated transparently, addressed uncertainty head-on, and made sure nobody felt left behind during the transition.",
        "{name} made the call to pause {project} and re-baseline when they saw the scope had drifted beyond what was achievable. It was an uncomfortable decision, but the right one. Their ability to make a hard call and bring others along with them is a real leadership strength.",
        "Watching {name} in a room full of senior stakeholders is impressive. They're prepared, direct, and confident without being arrogant. They represent the team credibly and come back with clear commitments that they actually deliver on.",
        "{name} identified that one of their direct reports was on a path toward burnout before anyone else noticed. They intervened thoughtfully — adjusted workload, had honest conversations, and supported a brief period of recovery. That person is now thriving. That's what great people leadership looks like.",
        "{name} volunteered to lead the change management workstream for {project} without being asked. They built the stakeholder engagement plan, ran the communication cadence, and managed resistance with patience and data. Adoption is at {metric1}% — well above target.",
        "When an escalation threatened to derail the {project} programme, {name} navigated a room with three very senior, very conflicted stakeholders. In two hours they got alignment on a path forward. That takes confidence, preparation, and real interpersonal skill.",
    ],
    "Execution & Delivery": [
        "{name} delivered the {project} phase with zero defects and two days ahead of schedule, despite the team losing a key contributor mid-sprint. They quietly absorbed extra work, reprioritised intelligently, and never once made it seem like a problem.",
        "Quarter after quarter, {name} is the person on the team you can count on absolutely. This quarter they managed {metric1} concurrent workstreams and delivered on all of them. Reliability at that level is genuinely rare.",
        "The {project} deliverable {name} submitted was exceptional. It was not just complete and on time — it was clearly structured, well-evidenced, and required almost no revision. That level of quality makes everyone around them more effective.",
        "{name} took on the most complex piece of the {project} implementation and delivered it without a single escalation. When I asked how, they showed me a detailed risk log they'd been maintaining since week one. Execution excellence doesn't happen by accident.",
        "I want to recognise the sheer volume of high-quality work {name} has produced this quarter. They managed to complete {metric1} projects, all on time, while simultaneously onboarding two new tools and attending a training programme. Exceptional work ethic and organisation.",
        "When the {project} delivery was threatened by a late dependency from an external vendor, {name} didn't wait to escalate — they built a workaround that kept us on track. The delivery landed on time. The client never knew there had been a risk.",
        "{name} set a new standard for how we document technical decisions. Every piece of work they deliver comes with clear context, decision rationale, and handover notes. It's made our knowledge retention significantly better and reduced onboarding time for new team members.",
        "The {project} post-launch metrics speak for themselves: {metric1}% uptime in the first month, zero critical bugs, and a deployment process that other teams are now adopting as a template. That outcome is a direct result of {name}'s rigorous approach to delivery.",
        "{name} committed to an aggressive timeline that many thought was unrealistic. They broke it down, identified every dependency, flagged risks early, and delivered. On time, to spec. When they commit to something, you can take it to the bank.",
        "What I find remarkable about {name} is that quality never slips when pace increases. During the busiest quarter in our team's history, their output was as thorough and well-considered as it is when things are quiet. That consistency under pressure is a real strength.",
        "{name} managed a rollout that touched {metric1} systems across {metric2} regions simultaneously. The logistics alone were staggering. They pulled it off without a major incident, and the post-implementation review cited their preparation as the single biggest success factor.",
        "Faced with an unclear brief and a fixed deadline, {name} did exactly the right thing: they clarified scope immediately, aligned stakeholders early, and delivered something that exceeded expectations. Ambiguity doesn't slow them down — they resolve it.",
    ],
    "Values & Culture": [
        "{name} noticed that a colleague was struggling during a difficult personal period and created space for them — covered some meetings, quietly redistributed workload, and checked in regularly without making it a big deal. That kind of quiet care is what makes a team feel like a team.",
        "At the all-hands, {name} stood up and shared a moment where they had made a mistake, what they'd learned, and what they'd do differently. It was one of the most powerful moments of the session. Vulnerability and psychological safety have to be modelled from within the team.",
        "{name} consistently calls out behaviour that doesn't reflect our values — not loudly or destructively, but directly and constructively. They've done this at least three times this quarter in situations where most people would have stayed quiet. Integrity is not a one-time act.",
        "When a difficult hiring decision was being made, {name} ensured the process was fair, that every candidate was evaluated on the same criteria, and that the debrief was structured and bias-aware. We hire better because of how they show up in these moments.",
        "{name} set up a regular 'open door' coffee hour that any employee can join, regardless of team or seniority. {metric1} people have attended so far. It's become a genuine point of connection across the organisation and has visibly improved cross-team relationships.",
        "I've watched {name} make decisions under real financial pressure without cutting corners on ethics. When a shortcut was available that would have been difficult to detect externally, they flagged it internally and chose the harder, right path. That's the kind of integrity that defines our culture.",
        "{name} led our community volunteer initiative this quarter and recruited {metric1} colleagues to participate. They handled logistics, maintained energy throughout, and wrote a reflection piece that was shared company-wide. The response was extraordinary.",
        "One of the things that makes {name} exceptional is how they treat every single person — the intern, the CEO, the facilities team — with the same level of respect and genuine interest. You notice it immediately, and it sets a standard for everyone who works with them.",
        "{name} gave an honest, uncomfortable piece of feedback to a senior stakeholder in a forum where that took real courage. They were respectful but clear, and ultimately that feedback led to a meaningful change in how we approach {project}. Speaking truth is a cultural act.",
        "The inclusion workshop {name} designed and facilitated this quarter reached {metric1} employees across {metric2} teams. Post-session surveys showed a significant shift in how people think about belonging at work. Changing culture through learning takes persistence and skill — they have both.",
        "{name} quietly advocates for people who aren't in the room. More than once I've seen them redirect a conversation to surface a perspective that was being overlooked. They don't do it for recognition — they do it because they believe every voice matters.",
        "During a period of significant uncertainty, {name} maintained a visible, optimistic, grounded presence. They acknowledged the difficulty honestly without amplifying anxiety. That kind of emotional steadiness is a form of leadership that's often overlooked but deeply important.",
    ],
    "Learning & Growth": [
        "{name} took on a completely new technical domain this quarter with no prior background and is now contributing independently. I've rarely seen someone learn as fast and as deliberately — they sought out the right resources, asked the right questions, and applied learning immediately.",
        "What distinguishes {name} is how they respond to feedback. In the last six months I've given them three pieces of difficult feedback and all three have resulted in visible, sustained change. That kind of coachability is genuinely rare and deeply valuable.",
        "{name} coaches {metric1} junior colleagues on a regular basis. The evidence is in the results: two of them have been promoted this year, and all three cite {name} as a formative influence. Developing talent is one of the most valuable things a senior person can do.",
        "When our team had to pivot to an entirely new technical stack mid-project, {name} was the first to skill up and the first to start helping others do the same. They turned a moment of disruption into a team learning opportunity.",
        "{name} completed three certifications this quarter — all relevant, all applied immediately to their work. More importantly, they immediately built internal sessions to share what they'd learned with the rest of the team. Growth that stays personal is wasted; {name} understands that.",
        "After receiving critical feedback on their presentation style, {name} took a communication course, practised with peers, and delivered one of the most compelling product reviews we've had this quarter. That kind of response to feedback — fast, committed, visible — is exceptional.",
        "{name} asked to be stretched into a domain outside their comfort zone, handled it with focus and maturity, and has now built a new capability that the team genuinely needed. Proactive self-development is how organisations grow their own talent.",
        "The internal wiki {name} has been building over the past two quarters has become a primary reference resource for the entire {dept1} team. {metric1} unique pages, regularly updated, well-indexed. They turned their own learning journey into institutional knowledge.",
        "{name} ran a book club this quarter focused on {project}-adjacent skills. {metric1} people joined. The conversations have genuinely changed how we think about the problem space. Learning communities don't build themselves — someone has to start them.",
        "I've watched {name} deliberately seek out people who challenge their thinking, not just those who confirm it. The intellectual humility and curiosity that implies is rare. It shows up in the quality and range of their ideas, which have measurably improved this year.",
        "{name} identified a skills gap on the team that was slowing down delivery. Rather than waiting for the L&D team to address it, they designed and ran a {metric1}-session internal training series. Delivery velocity in that area has improved noticeably since.",
        "Every time {name} finishes a significant project they write a thorough retrospective — what worked, what didn't, and what they'd do differently. Over the past year, those retrospectives have influenced how at least {metric1} other projects were structured.",
    ],
    "Operational Excellence": [
        "{name} conducted an end-to-end review of our {project} process and identified {metric1} steps that added no value. After stakeholder alignment, they removed them. The same outcome now takes {metric2} hours instead of two days. That's not marginal improvement — it's transformation.",
        "A compliance audit that {name} flagged internally prevented what could have been a very public and costly regulatory issue. They identified the exposure, quantified the risk, escalated with the right framing, and stayed involved through remediation. That's risk management at its best.",
        "{name} renegotiated three vendor contracts this quarter, achieving a combined saving of approximately ${metric1}k without any reduction in service level. Their preparation was meticulous — benchmarks, alternatives, BATNA clearly defined.",
        "The new governance framework {name} designed for {project} has brought structure to a previously ad-hoc process. Decision rights are clear, escalation paths are defined, and we haven't had a stalled decision in two months. Simple, effective, sticky.",
        "{name} introduced an SLA monitoring dashboard that the {dept1} team now uses daily. Before it existed, breaches were often discovered after the fact. Since launch, we've reduced SLA breaches by {metric1}% because issues are spotted and addressed in real time.",
        "When a supply chain disruption threatened the {project} timeline, {name} had already prepared a contingency plan. While others were still assessing the situation, they were executing. The project landed on time. Scenario planning and operational readiness — both on display.",
        "{name} led the ISO certification process for our {dept1} team from start to finish. Fourteen months of consistent, unglamorous, detail-oriented work. We passed first time. The auditor described our documentation as 'among the most thorough they had seen.' That's {name}'s standard.",
        "The automated reconciliation process {name} built has eliminated {metric1} hours of manual work per month across the {dept1} team. The error rate has also dropped to near zero. This is what it looks like when operational thinking and technical capability meet.",
        "{name} spotted a data quality issue in our reporting that had been silently skewing executive metrics for months. They traced it back to the source, documented the lineage, implemented a fix, and backfilled the historical data. The board now has accurate numbers.",
        "After a near-miss incident on {project}, {name} ran a root cause analysis, built a comprehensive risk register, and designed three preventive controls that have since been adopted as standard practice. They turned a bad experience into lasting institutional protection.",
        "{name} redesigned the procurement approval workflow to remove unnecessary sign-off steps that were adding {metric1} days to average cycle time. The new workflow is compliant, faster, and has been adopted by two other departments.",
        "The cost-benefit analysis {name} produced for the {project} investment decision was one of the most rigorous I've seen. It informed a multi-million dollar decision and has been used as a template for similar analyses across the business.",
    ],
}

# Cross-category blended messages (35% of awards will use these)
CROSS_CATEGORY_TEMPLATES = [
    {
        "primary": "Innovation & Problem Solving",
        "secondary": "Collaboration & Teamwork",
        "message": "{name} tackled one of the hardest technical problems we've faced on {project} — and they didn't do it alone. They pulled in expertise from {dept1} and {dept2}, ran collaborative problem-solving sessions, and built a solution that the whole team understands and can maintain. The innovation was real, but so was the way they brought people with them."
    },
    {
        "primary": "Leadership & Influence",
        "secondary": "Execution & Delivery",
        "message": "{name} led the {project} programme from ambiguous brief to production in {metric1} weeks — a timeline that required both clear strategic direction and relentless operational discipline. They made the hard calls early, kept the team focused on what mattered, and delivered every milestone on time. Rare combination of vision and execution."
    },
    {
        "primary": "Customer Impact",
        "secondary": "Innovation & Problem Solving",
        "message": "A client came to us with a problem we'd never encountered before — a failure mode specific to their configuration that our standard playbook didn't cover. {name} refused to give a generic answer. They dug into the root cause, designed a bespoke solution in real time, and had the client back up and running within {metric1} hours. The client called their CEO to say how impressed they were."
    },
    {
        "primary": "Execution & Delivery",
        "secondary": "Collaboration & Teamwork",
        "message": "The {project} delivery involved coordinating {metric1} people across {metric2} time zones with genuinely competing priorities. {name} built the delivery framework, ran the ceremonies, resolved blockers before they became escalations, and created an environment where everyone knew what they were doing and why. Delivered on time, under budget, and the team is proud of the output."
    },
    {
        "primary": "Learning & Growth",
        "secondary": "Collaboration & Teamwork",
        "message": "{name} came back from a conference and immediately organised a lunch-and-learn to share what they'd learned with the team. They didn't just present — they facilitated a discussion, connected the ideas to our specific context, and created space for people to challenge and build on them. {metric1} team members attended and the follow-up conversations have been genuinely generative."
    },
    {
        "primary": "Values & Culture",
        "secondary": "Leadership & Influence",
        "message": "During the restructure, {name} could have protected their own team at the expense of others. They didn't. They advocated for a fair process, made sure quieter voices were heard in planning sessions, and modelled the kind of inclusive leadership they talk about in our culture documents. People noticed, and it set a tone for how the change was experienced across the organisation."
    },
    {
        "primary": "Operational Excellence",
        "secondary": "Innovation & Problem Solving",
        "message": "{name} looked at a manual process that had been in place for years and asked why. That question led to a six-week redesign project that automated {metric1}% of the work, reduced error rates by {metric2}%, and freed up the team to focus on higher-value activities. They didn't just optimise the existing process — they reimagined it."
    },
    {
        "primary": "Customer Impact",
        "secondary": "Collaboration & Teamwork",
        "message": "Solving the {project} client issue required {name} to coordinate three internal teams simultaneously while managing client expectations in real time. They held both threads perfectly — never letting the client feel the internal complexity, and never letting the internal teams lose sight of the client outcome. The client retained, expanded, and became a reference. The internal teams respected the coordination.",
    },
    {
        "primary": "Leadership & Influence",
        "secondary": "Values & Culture",
        "message": "{name} made a decision on {project} that was right but not popular. They took the time to explain their reasoning clearly, acknowledged the discomfort it created, and held firm without being defensive. Over the following weeks, as the outcome proved them right, they were generous in sharing credit with the team. That's principled leadership.",
    },
    {
        "primary": "Innovation & Problem Solving",
        "secondary": "Execution & Delivery",
        "message": "What made {name}'s work on {project} exceptional was that the idea was creative and the execution was flawless. They didn't just propose something new — they built the proof of concept, ran the pilot, iterated on feedback, and shipped to production in {metric1} weeks. An idea without delivery is just an idea. {name} delivered both.",
    },
]

# ── Employee pool ─────────────────────────────────────────────────────────────
FIRST_NAMES = [
    "James", "Emma", "Oliver", "Ava", "Noah", "Sophia", "Liam", "Isabella",
    "Ethan", "Mia", "Aiden", "Charlotte", "Lucas", "Amelia", "Mason",
    "Harper", "Logan", "Evelyn", "Alexander", "Abigail", "Elijah", "Emily",
    "Jayden", "Elizabeth", "Ryan", "Sofia", "Daniel", "Madison", "Michael",
    "Chloe", "Benjamin", "Ella", "Samuel", "Grace", "Joseph", "Scarlett",
    "David", "Lily", "Carter", "Hannah", "Wyatt", "Aria", "Julian", "Riley",
    "Priya", "Rahul", "Aisha", "Mohammed", "Yuki", "Chen", "Jin", "Fatima",
    "Carlos", "Maria", "Luca", "Giulia", "Sven", "Ingrid", "Kwame", "Amara",
    "Tariq", "Nadia", "Hiroshi", "Keiko", "Andile", "Zara", "Ivan", "Natasha",
    "Felipe", "Isabela", "Kai", "Mele", "Dmitri", "Anya", "Jamal", "Aaliyah",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Wilson", "Martinez", "Anderson", "Taylor", "Thomas", "Jackson",
    "White", "Harris", "Thompson", "Young", "Allen", "King", "Wright",
    "Scott", "Green", "Baker", "Adams", "Nelson", "Hill", "Ramirez",
    "Campbell", "Mitchell", "Roberts", "Carter", "Phillips", "Evans",
    "Turner", "Torres", "Parker", "Collins", "Edwards", "Stewart",
    "Patel", "Kumar", "Singh", "Zhang", "Wang", "Chen", "Kim", "Park",
    "Okafor", "Diallo", "Mensah", "Nakamura", "Santos", "Ferreira",
    "Nguyen", "Tran", "Johansson", "Lindqvist", "Müller", "Fischer",
    "Rossi", "Bianchi", "Dubois", "Laurent", "Osei", "Asante",
]


def make_employee_pool(n: int = 500) -> pd.DataFrame:
    bu_choices = random.choices(BUSINESS_UNITS, k=n)
    records = []
    seen_names = set()
    for i in range(n):
        bu = bu_choices[i]
        dept = random.choice(DEPARTMENTS[bu])
        title = random.choice(JOB_TITLES[bu])
        # Ensure unique-ish names
        for _ in range(10):
            fname = random.choice(FIRST_NAMES)
            lname = random.choice(LAST_NAMES)
            full = f"{fname} {lname}"
            if full not in seen_names:
                seen_names.add(full)
                break
        records.append({
            "emp_id": f"EMP{i+1:04d}",
            "name": full,
            "job_title": title,
            "department_name": dept,
            "business_unit_name": bu,
            # Award weight: power-law distribution — some employees are stars
            "award_weight": np.random.power(0.4) + 0.05,
        })
    return pd.DataFrame(records)


def seasonal_date(start: datetime, end: datetime) -> datetime:
    """
    Generate award dates with realistic seasonality:
    Q4 (Oct-Dec) ~35%, Q3 ~25%, Q2 ~25%, Q1 ~15%
    Also spikes in Dec and March (year-end / Q1 close).
    """
    # Pick a random month weighted by season
    month_weights = [
        0.05,  # Jan — quiet post-holiday
        0.06,  # Feb
        0.09,  # Mar — Q1 close
        0.07,  # Apr
        0.07,  # May
        0.08,  # Jun — H1 close
        0.07,  # Jul
        0.07,  # Aug
        0.09,  # Sep — Q3 close
        0.10,  # Oct
        0.11,  # Nov
        0.14,  # Dec — year-end peak
    ]
    year_span = (end.year - start.year) + 1
    year = random.randint(start.year, end.year)
    month = random.choices(range(1, 13), weights=month_weights, k=1)[0]
    # Cap to valid date range
    dt = datetime(year, month, random.randint(1, 28))
    if dt < start:
        dt = start
    if dt > end:
        dt = end
    return dt


def make_message(category: str, rec_name: str) -> str:
    first_name = rec_name.split()[0]
    templates = MESSAGE_TEMPLATES[category]
    tpl = random.choice(templates)
    dept_list = [d for depts in DEPARTMENTS.values() for d in depts]
    return tpl.format(
        name=first_name,
        project=random.choice(PROJECTS),
        dept1=random.choice(dept_list),
        dept2=random.choice(dept_list),
        metric1=random.choice([7, 10, 12, 15, 18, 20, 23, 25, 30, 35, 40, 50, 60, 75]),
        metric2=random.choice([2, 3, 4, 5, 6, 8, 10, 12]),
    )


def make_cross_message(template: dict, rec_name: str) -> str:
    first_name = rec_name.split()[0]
    dept_list = [d for depts in DEPARTMENTS.values() for d in depts]
    return template["message"].format(
        name=first_name,
        project=random.choice(PROJECTS),
        dept1=random.choice(dept_list),
        dept2=random.choice(dept_list),
        metric1=random.choice([4, 6, 7, 10, 12, 14, 15, 18, 20, 25, 30, 40, 50, 80, 90]),
        metric2=random.choice([2, 3, 4, 5, 6, 8, 10]),
    )


def generate_awards(employees: pd.DataFrame, n_awards: int,
                    include_annotations: bool = False) -> pd.DataFrame:
    start_date = datetime(2022, 1, 1)
    end_date   = datetime(2025, 6, 30)
    categories = list(TAXONOMY["recognition_taxonomy"].keys())

    # Normalise award weights for recipient sampling
    weights = employees["award_weight"].values
    weights = weights / weights.sum()

    records = []

    for i in range(n_awards):
        rec_idx = np.random.choice(len(employees), p=weights)
        rec     = employees.iloc[rec_idx]
        nom     = employees.sample(1).iloc[0]

        # BU-weighted primary category
        bu = rec["business_unit_name"]
        if bu == "Engineering":
            cat_weights = [0.12, 0.08, 0.28, 0.15, 0.20, 0.05, 0.07, 0.05]
        elif bu == "Sales & Marketing":
            cat_weights = [0.10, 0.35, 0.10, 0.15, 0.13, 0.05, 0.07, 0.05]
        elif bu == "Customer Success":
            cat_weights = [0.18, 0.35, 0.08, 0.10, 0.12, 0.06, 0.06, 0.05]
        elif bu == "People & Culture":
            cat_weights = [0.18, 0.04, 0.05, 0.22, 0.06, 0.26, 0.15, 0.04]
        elif bu == "Finance & Strategy":
            cat_weights = [0.08, 0.05, 0.12, 0.15, 0.20, 0.08, 0.08, 0.24]
        elif bu == "Legal & Compliance":
            cat_weights = [0.08, 0.06, 0.10, 0.12, 0.18, 0.10, 0.08, 0.28]
        else:
            cat_weights = [0.15, 0.10, 0.15, 0.15, 0.15, 0.12, 0.10, 0.08]

        # 35% chance of a cross-category (multi-theme) award
        is_cross = random.random() < 0.35
        if is_cross:
            cross_tpl = random.choice(CROSS_CATEGORY_TEMPLATES)
            primary_cat   = cross_tpl["primary"]
            secondary_cat = cross_tpl["secondary"]
            message       = make_cross_message(cross_tpl, rec["name"])
        else:
            primary_cat   = random.choices(categories, weights=cat_weights, k=1)[0]
            secondary_cat = None
            message       = make_message(primary_cat, rec["name"])

        cat_data   = TAXONOMY["recognition_taxonomy"][primary_cat]
        subcategory = random.choice(cat_data["subcategories"])
        award_date  = seasonal_date(start_date, end_date)

        row = {
            "award_id":               f"AWD{i+1:06d}",
            "title":                  random.choice(AWARD_TITLES),
            "message":                message,
            "award_reason":           random.choice(AWARD_REASONS),
            "award_date":             award_date.strftime("%Y-%m-%d"),
            "value":                  random.choice([25, 50, 100, 150, 200, 500]),
            "rec_id":                 rec["emp_id"],
            "rec_name":               rec["name"],
            "rec_job_title":          rec["job_title"],
            "rec_department_name":    rec["department_name"],
            "rec_business_unit_name": rec["business_unit_name"],
            "nom_id":                 nom["emp_id"],
            "nom_name":               nom["name"],
            "nom_job_title":          nom["job_title"],
            "nom_department_name":    nom["department_name"],
            "nom_business_unit_name": nom["business_unit_name"],
        }

        if include_annotations:
            sec_data = TAXONOMY["recognition_taxonomy"].get(secondary_cat, {}) if secondary_cat else {}
            row.update({
                "category_name":           primary_cat,
                "category_id":             cat_data["id"],
                "subcategory_name":        subcategory["name"],
                "subcategory_id":          subcategory["id"],
                "secondary_category_name": secondary_cat or "",
                "secondary_category_id":   sec_data.get("id", ""),
                "reason":                  (
                    f"Primary: {subcategory['name'].lower()}."
                    + (f" Also reflects {secondary_cat}." if secondary_cat else "")
                ),
            })

        records.append(row)

    return pd.DataFrame(records)


# ── Generate ──────────────────────────────────────────────────────────────────
def main():
    print("Generating employee pool (500 employees)...")
    employees = make_employee_pool(500)

    sizes = {"small": 500, "medium": 5_000, "large": 20_000}

    for name, n in sizes.items():
        print(f"Generating awards_{name}.csv  ({n:,} records)...")
        df = generate_awards(employees, n, include_annotations=False)
        df.to_csv(OUT_DIR / f"awards_{name}.csv", index=False)

    for name in ["small", "medium"]:
        n = sizes[name]
        print(f"Generating annotated_{name}.csv ({n:,} records)...")
        df = generate_awards(employees, n, include_annotations=True)
        df.to_csv(OUT_DIR / f"annotated_{name}.csv", index=False)

    print("Saving sample_taxonomy.json...")
    with open(OUT_DIR / "sample_taxonomy.json", "w") as f:
        json.dump(TAXONOMY, f, indent=2)

    print(f"\nAll files saved to {OUT_DIR}/")
    for p in sorted(OUT_DIR.glob("*")):
        print(f"  {p.name:<38} {p.stat().st_size / 1024:>8.1f} KB")

    # Print a sample cross-category record to verify
    print("\nSample cross-category record:")
    df_sample = pd.read_csv(OUT_DIR / "annotated_small.csv")
    cross = df_sample[df_sample["secondary_category_name"] != ""].head(1)
    if not cross.empty:
        r = cross.iloc[0]
        print(f"  Primary:   {r['category_name']} ({r['category_id']})")
        print(f"  Secondary: {r['secondary_category_name']} ({r['secondary_category_id']})")
        print(f"  Message:   {r['message'][:120]}...")


if __name__ == "__main__":
    main()


# ── Org structure ─────────────────────────────────────────────────────────────
BUSINESS_UNITS = [
    "Engineering", "Sales & Marketing", "People & Culture",
    "Finance & Strategy", "Operations", "Customer Success",
    "Legal & Compliance", "Product & Design",
]

DEPARTMENTS = {
    "Engineering":          ["Backend Engineering", "Frontend Engineering", "Data Engineering",
                             "DevOps & Infrastructure", "Security Engineering", "QA & Testing"],
    "Sales & Marketing":    ["Enterprise Sales", "SMB Sales", "Digital Marketing",
                             "Brand & Communications", "Revenue Operations"],
    "People & Culture":     ["Talent Acquisition", "HR Business Partners", "L&D",
                             "Total Rewards", "Employee Experience"],
    "Finance & Strategy":   ["FP&A", "Accounting", "Corporate Strategy", "Investor Relations"],
    "Operations":           ["Supply Chain", "Procurement", "Facilities", "Business Operations"],
    "Customer Success":     ["Customer Onboarding", "Account Management",
                             "Technical Support", "Customer Insights"],
    "Legal & Compliance":   ["Legal Counsel", "Regulatory Affairs", "Risk & Compliance"],
    "Product & Design":     ["Product Management", "UX Research", "UI Design",
                             "Product Analytics"],
}

JOB_TITLES = {
    "Engineering":          ["Software Engineer", "Senior Software Engineer", "Staff Engineer",
                             "Principal Engineer", "Engineering Manager", "VP Engineering",
                             "Data Engineer", "ML Engineer", "Site Reliability Engineer"],
    "Sales & Marketing":    ["Account Executive", "Senior AE", "Sales Manager",
                             "Marketing Manager", "Content Strategist", "Demand Gen Manager",
                             "VP Sales", "SDR", "Field Marketing Manager"],
    "People & Culture":     ["HR Business Partner", "Recruiter", "Senior Recruiter",
                             "L&D Specialist", "Compensation Analyst", "People Operations Manager",
                             "Chief People Officer"],
    "Finance & Strategy":   ["Financial Analyst", "Senior Financial Analyst", "Controller",
                             "FP&A Manager", "CFO", "Strategy Manager"],
    "Operations":           ["Operations Analyst", "Supply Chain Manager", "Procurement Manager",
                             "Operations Director", "Facilities Manager"],
    "Customer Success":     ["Customer Success Manager", "Senior CSM", "Technical Support Engineer",
                             "Onboarding Specialist", "VP Customer Success"],
    "Legal & Compliance":   ["Legal Counsel", "Senior Counsel", "Compliance Officer",
                             "Risk Manager", "General Counsel"],
    "Product & Design":     ["Product Manager", "Senior PM", "Principal PM",
                             "UX Researcher", "UX Designer", "Head of Design", "VP Product"],
}

AWARD_REASONS = [
    "Above & Beyond", "Team Player", "Innovation", "Customer Focus",
    "Leadership", "Values Champion", "Problem Solver", "Mentor of the Month",
    "Project Excellence", "Going the Extra Mile",
]

AWARD_TITLES = [
    "Spotlight Award", "Bravo Award", "Gold Star", "High Five",
    "Kudos", "Rising Star", "Champion Award", "Impact Award",
    "Excellence Award", "Team Hero",
]

# ── Taxonomy + messages ───────────────────────────────────────────────────────
TAXONOMY = {
    "recognition_taxonomy": {
        "Collaboration & Teamwork": {
            "id": "A",
            "description": "Recognition for working effectively with others, supporting peers, and building team cohesion.",
            "subcategories": [
                {"id": "A1", "name": "Cross-functional Collaboration"},
                {"id": "A2", "name": "Peer Support & Mentoring"},
                {"id": "A3", "name": "Knowledge Sharing"},
                {"id": "A4", "name": "Team Morale Building"},
            ]
        },
        "Customer Impact": {
            "id": "B",
            "description": "Recognition for delivering exceptional value to customers and improving customer outcomes.",
            "subcategories": [
                {"id": "B1", "name": "Customer Problem Resolution"},
                {"id": "B2", "name": "Proactive Customer Engagement"},
                {"id": "B3", "name": "Customer Satisfaction Improvement"},
                {"id": "B4", "name": "Customer Retention"},
            ]
        },
        "Innovation & Problem Solving": {
            "id": "C",
            "description": "Recognition for creative thinking, process improvement, and tackling complex challenges.",
            "subcategories": [
                {"id": "C1", "name": "Process Improvement"},
                {"id": "C2", "name": "Creative Problem Solving"},
                {"id": "C3", "name": "New Idea Implementation"},
                {"id": "C4", "name": "Technical Innovation"},
            ]
        },
        "Leadership & Influence": {
            "id": "D",
            "description": "Recognition for guiding teams, making decisions under pressure, and inspiring others.",
            "subcategories": [
                {"id": "D1", "name": "Strategic Decision Making"},
                {"id": "D2", "name": "Team Development"},
                {"id": "D3", "name": "Change Management"},
                {"id": "D4", "name": "Executive Presence"},
            ]
        },
        "Execution & Delivery": {
            "id": "E",
            "description": "Recognition for delivering results on time, with quality, despite obstacles.",
            "subcategories": [
                {"id": "E1", "name": "On-time Delivery"},
                {"id": "E2", "name": "Quality of Work"},
                {"id": "E3", "name": "Deadline Management"},
                {"id": "E4", "name": "Reliability & Consistency"},
            ]
        },
        "Values & Culture": {
            "id": "F",
            "description": "Recognition for embodying company values, promoting culture, and ethical behaviour.",
            "subcategories": [
                {"id": "F1", "name": "Living Company Values"},
                {"id": "F2", "name": "Inclusion & Belonging"},
                {"id": "F3", "name": "Integrity & Trust"},
                {"id": "F4", "name": "Community Contribution"},
            ]
        },
        "Learning & Growth": {
            "id": "G",
            "description": "Recognition for continuous learning, upskilling, and supporting others' development.",
            "subcategories": [
                {"id": "G1", "name": "Personal Development"},
                {"id": "G2", "name": "Coaching Others"},
                {"id": "G3", "name": "Embracing Feedback"},
                {"id": "G4", "name": "Skill Expansion"},
            ]
        },
        "Operational Excellence": {
            "id": "H",
            "description": "Recognition for improving efficiency, reducing costs, and streamlining operations.",
            "subcategories": [
                {"id": "H1", "name": "Cost Reduction"},
                {"id": "H2", "name": "Process Efficiency"},
                {"id": "H3", "name": "Risk Mitigation"},
                {"id": "H4", "name": "Compliance & Governance"},
            ]
        },
    }
}

# Message templates per category
MESSAGE_TEMPLATES = {
    "Collaboration & Teamwork": [
        "{name} went above and beyond to help our team during the {project} launch. Their willingness to jump in at a moment's notice made all the difference.",
        "I want to recognise {name} for their incredible support during the {project} crunch. They stayed late, shared their expertise, and kept team spirits high.",
        "{name} has been an amazing cross-functional partner. They brought together {dept1} and {dept2} teams seamlessly and ensured everyone was aligned.",
        "Working with {name} on {project} was a masterclass in collaboration. They facilitated communication across teams and made sure no one was left behind.",
        "{name} consistently lifts up those around them. Their mentorship of junior team members is invaluable — they make the whole team better.",
    ],
    "Customer Impact": [
        "{name} resolved a critical issue for one of our top clients within hours, preventing a potential churn situation. Truly exceptional customer focus.",
        "Thanks to {name}'s proactive outreach, we turned a frustrated customer into one of our biggest advocates. Their empathy and persistence made it happen.",
        "{name} has consistently received the highest CSAT scores on the team. Their dedication to customer satisfaction is second to none.",
        "When our client hit a major roadblock on {project}, {name} personally stepped in and worked with them to find a solution. Outstanding commitment.",
        "{name}'s creative approach to onboarding reduced our time-to-value by 30%. Customers keep mentioning how smooth the experience was.",
    ],
    "Innovation & Problem Solving": [
        "{name} identified a critical bottleneck in our {project} pipeline and designed an elegant solution that saved the team hours every week.",
        "When we hit a wall on {project}, {name} came up with a creative workaround that nobody else had considered. A true problem solver.",
        "{name} built a new automation tool that eliminated a manual process entirely, saving the team approximately 10 hours per week.",
        "I'm constantly impressed by {name}'s ability to look at a problem from a fresh angle. Their solution to our {project} challenge was brilliant.",
        "{name} proposed and implemented a process improvement that cut our deployment time in half. This kind of innovation drives us forward.",
    ],
    "Leadership & Influence": [
        "{name} stepped up during a critical phase of {project} when we needed strong leadership. They made tough decisions quickly and kept the team focused.",
        "Without {name}'s steady hand during the {project} transition, we would have struggled. Their calm leadership under pressure was exactly what the team needed.",
        "{name} has grown into a remarkable leader. They coach their team, push for excellence, and lead by example every single day.",
        "Watching {name} navigate a difficult stakeholder conversation with poise and clarity was inspiring. They represent what great leadership looks like.",
        "{name} championed the change management process for our {project} rollout. Their strategic thinking and communication kept everyone on board.",
    ],
    "Execution & Delivery": [
        "{name} delivered {project} ahead of schedule without compromising quality. Their planning and execution skills are exceptional.",
        "Despite significant obstacles, {name} ensured {project} was delivered on time and to the highest standard. Their resilience is admirable.",
        "{name} is the most reliable person on our team. When they commit to a deadline, it happens — no matter what.",
        "The quality of work {name} delivered on {project} set a new standard for the team. Every detail was thoroughly considered.",
        "{name} managed multiple competing priorities simultaneously and delivered on all fronts. Their consistency under pressure is remarkable.",
    ],
    "Values & Culture": [
        "{name} consistently embodies our company values — especially in how they treat everyone with respect and inclusion.",
        "I've never met anyone who lives and breathes our culture like {name}. They are the heart of our team.",
        "{name} created an environment where everyone on the team feels heard and valued. That kind of inclusive leadership is rare.",
        "{name} stood up for what was right in a difficult situation, demonstrating the kind of integrity that defines our culture.",
        "{name} volunteered to lead our community initiative and brought the whole team together around something meaningful.",
    ],
    "Learning & Growth": [
        "{name} took on a completely new technical domain and became proficient faster than anyone expected. Their dedication to learning is inspiring.",
        "I've watched {name} actively seek feedback and use it to grow visibly over the past quarter. Their self-awareness is remarkable.",
        "{name} has been an incredible coach to three junior team members. They give their time generously and the results speak for themselves.",
        "{name} completed two certifications this quarter while maintaining full delivery. Their commitment to growth sets the bar for the team.",
        "The way {name} embraced new skills during our {project} shift showed real adaptability. They led by example and encouraged others to grow too.",
    ],
    "Operational Excellence": [
        "{name} identified a compliance risk in our process before it became a real issue. Their attention to detail potentially saved us from significant exposure.",
        "Thanks to {name}'s process redesign, we reduced costs in the {dept1} team by 20% without any drop in quality.",
        "{name} streamlined our reporting process, cutting the time from 3 days to 4 hours. That kind of efficiency improvement is transformative.",
        "{name} led a risk assessment that uncovered three areas of concern we hadn't previously considered. Their governance work is invaluable.",
        "The operational improvements {name} drove in {project} will save the company significant time and money. Real impact.",
    ],
}

PROJECTS = [
    "Q4 product launch", "Salesforce migration", "cloud infrastructure upgrade",
    "annual compliance review", "customer portal redesign", "Series B fundraise",
    "global ERP rollout", "data warehouse migration", "mobile app relaunch",
    "cost optimisation initiative", "new hire onboarding redesign",
    "cybersecurity audit", "pricing strategy overhaul", "API integration project",
]


# ── Employee pool ─────────────────────────────────────────────────────────────
FIRST_NAMES = [
    "James", "Emma", "Oliver", "Ava", "Noah", "Sophia", "Liam", "Isabella",
    "Ethan", "Mia", "Aiden", "Charlotte", "Lucas", "Amelia", "Mason",
    "Harper", "Logan", "Evelyn", "Alexander", "Abigail", "Elijah", "Emily",
    "Jayden", "Elizabeth", "Ryan", "Sofia", "Daniel", "Madison", "Michael",
    "Chloe", "Benjamin", "Ella", "Samuel", "Grace", "Joseph", "Scarlett",
    "David", "Lily", "Carter", "Hannah", "Wyatt", "Aria", "Julian", "Riley",
    "Priya", "Rahul", "Aisha", "Mohammed", "Yuki", "Chen", "Jin", "Fatima",
    "Carlos", "Maria", "Luca", "Giulia", "Sven", "Ingrid", "Kwame", "Amara",
]
LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Wilson", "Martinez", "Anderson", "Taylor", "Thomas", "Jackson",
    "White", "Harris", "Thompson", "Young", "Allen", "King", "Wright",
    "Scott", "Green", "Baker", "Adams", "Nelson", "Hill", "Ramirez",
    "Campbell", "Mitchell", "Roberts", "Carter", "Phillips", "Evans",
    "Turner", "Torres", "Parker", "Collins", "Edwards", "Stewart",
    "Patel", "Kumar", "Singh", "Zhang", "Wang", "Chen", "Kim", "Park",
    "Okafor", "Diallo", "Mensah", "Nakamura", "Santos", "Ferreira",
]


def make_employee_pool(n: int = 500) -> pd.DataFrame:
    bu_choices = random.choices(BUSINESS_UNITS, k=n)
    records = []
    for i in range(n):
        bu = bu_choices[i]
        dept = random.choice(DEPARTMENTS[bu])
        title = random.choice(JOB_TITLES[bu])
        fname = random.choice(FIRST_NAMES)
        lname = random.choice(LAST_NAMES)
        records.append({
            "emp_id": f"EMP{i+1:04d}",
            "name": f"{fname} {lname}",
            "job_title": title,
            "department_name": dept,
            "business_unit_name": bu,
        })
    return pd.DataFrame(records)


def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


def make_message(category: str, rec_name: str) -> str:
    first_name = rec_name.split()[0]
    templates = MESSAGE_TEMPLATES[category]
    tpl = random.choice(templates)
    dept_list = [d for depts in DEPARTMENTS.values() for d in depts]
    return tpl.format(
        name=first_name,
        project=random.choice(PROJECTS),
        dept1=random.choice(dept_list),
        dept2=random.choice(dept_list),
    )


def generate_awards(employees: pd.DataFrame, n_awards: int, include_annotations: bool = False) -> pd.DataFrame:
    start_date = datetime(2022, 1, 1)
    end_date = datetime(2025, 6, 30)

    categories = list(TAXONOMY["recognition_taxonomy"].keys())

    # Weight: some departments give more nominations
    records = []

    for i in range(n_awards):
        rec = employees.sample(1).iloc[0]
        nom = employees.sample(1).iloc[0]

        # Pick a category — weighted by BU to create interesting inequality
        bu = rec["business_unit_name"]
        if bu == "Engineering":
            cat_weights = [0.15, 0.10, 0.25, 0.15, 0.20, 0.05, 0.05, 0.05]
        elif bu == "Sales & Marketing":
            cat_weights = [0.10, 0.35, 0.10, 0.15, 0.15, 0.05, 0.05, 0.05]
        elif bu == "Customer Success":
            cat_weights = [0.20, 0.35, 0.10, 0.10, 0.10, 0.05, 0.05, 0.05]
        elif bu == "People & Culture":
            cat_weights = [0.20, 0.05, 0.05, 0.20, 0.05, 0.25, 0.15, 0.05]
        else:
            cat_weights = [0.15, 0.10, 0.15, 0.15, 0.15, 0.15, 0.10, 0.05]

        category = random.choices(categories, weights=cat_weights, k=1)[0]
        cat_data = TAXONOMY["recognition_taxonomy"][category]
        subcategory = random.choice(cat_data["subcategories"])

        award_date = random_date(start_date, end_date)
        message = make_message(category, rec["name"])

        row = {
            "award_id":               f"AWD{i+1:06d}",
            "title":                  random.choice(AWARD_TITLES),
            "message":                message,
            "award_reason":           random.choice(AWARD_REASONS),
            "award_date":             award_date.strftime("%Y-%m-%d"),
            "value":                  random.choice([25, 50, 100, 150, 200, 500]),
            "rec_id":                 rec["emp_id"],
            "rec_name":               rec["name"],
            "rec_job_title":          rec["job_title"],
            "rec_department_name":    rec["department_name"],
            "rec_business_unit_name": rec["business_unit_name"],
            "nom_id":                 nom["emp_id"],
            "nom_name":               nom["name"],
            "nom_job_title":          nom["job_title"],
            "nom_department_name":    nom["department_name"],
            "nom_business_unit_name": nom["business_unit_name"],
        }

        if include_annotations:
            row.update({
                "category_name":    category,
                "category_id":      cat_data["id"],
                "subcategory_name": subcategory["name"],
                "subcategory_id":   subcategory["id"],
                "reason":           f"Message reflects {subcategory['name'].lower()}",
            })

        records.append(row)

    return pd.DataFrame(records)


# ── Generate ──────────────────────────────────────────────────────────────────
def generate_outcomes(employees: pd.DataFrame, annotated_df: pd.DataFrame) -> pd.DataFrame:
    """
    Derive realistic employee outcomes from their recognition pattern.
    Creates correlations with noise so ML can find signal without perfect prediction.
    """
    from datetime import datetime
    max_date = pd.to_datetime(annotated_df["award_date"]).max()

    rows = []
    for _, emp in employees.iterrows():
        name = emp["name"]
        emp_awards = annotated_df[annotated_df["rec_name"] == name].copy()
        emp_awards["award_date"] = pd.to_datetime(emp_awards["award_date"], errors="coerce")

        total_awards = len(emp_awards)
        cat_diversity = emp_awards["category_name"].nunique() if total_awards > 0 else 0

        # Recognition gap: days since last award
        if total_awards > 0 and not emp_awards["award_date"].isna().all():
            last_award = emp_awards["award_date"].max()
            recognition_gap = int((max_date - last_award).days)
        else:
            recognition_gap = 999

        # Awards per quarter (recency-adjusted rate)
        date_range_days = (max_date - pd.Timestamp("2022-01-01")).days
        quarters = max(date_range_days / 90, 1)
        awards_per_quarter = round(total_awards / quarters, 2)

        # Has Innovation / Leadership recognition?
        cats = emp_awards["category_name"].tolist() if total_awards > 0 else []
        has_innovation = any("Innovation" in c for c in cats)
        has_leadership = any("Leadership" in c for c in cats)

        # Avg award value
        avg_value = float(emp_awards["value"].mean()) if total_awards > 0 and "value" in emp_awards.columns else 0.0

        # ── Derive outcomes with realistic signal + noise ──────────────────────
        # Performance rating: 1–5, driven by awards_per_quarter + diversity
        perf_base = 2.5 + awards_per_quarter * 0.4 + cat_diversity * 0.15
        perf_noise = np.random.normal(0, 0.4)
        performance_rating = round(float(np.clip(perf_base + perf_noise, 1.0, 5.0)), 1)

        # Promoted: higher if has innovation/leadership recognition, high diversity
        promo_prob = 0.08
        promo_prob += 0.12 if has_innovation else 0
        promo_prob += 0.10 if has_leadership else 0
        promo_prob += min(cat_diversity * 0.03, 0.15)
        promo_prob += min(awards_per_quarter * 0.05, 0.10)
        promo_prob += np.random.uniform(-0.05, 0.05)  # noise
        promoted = bool(np.random.random() < np.clip(promo_prob, 0.0, 0.85))

        # Left company: higher if recognition gap is long, low awards
        attrition_prob = 0.06
        attrition_prob += min(recognition_gap / 365 * 0.25, 0.25)
        attrition_prob += max(0, (0.5 - awards_per_quarter) * 0.10)
        attrition_prob -= 0.10 if has_leadership else 0
        attrition_prob += np.random.uniform(-0.04, 0.04)  # noise
        left_company = bool(np.random.random() < np.clip(attrition_prob, 0.0, 0.75))

        # Don't let promoted + left both be true for same period realistically
        if promoted:
            left_company = False

        rows.append({
            "emp_id":              emp["emp_id"],
            "employee_name":       name,
            "department":          emp["department_name"],
            "business_unit":       emp["business_unit_name"],
            "job_title":           emp["job_title"],
            "total_awards":        total_awards,
            "awards_per_quarter":  awards_per_quarter,
            "category_diversity":  cat_diversity,
            "recognition_gap_days": recognition_gap,
            "avg_award_value":     round(avg_value, 1),
            "has_innovation_recognition": has_innovation,
            "has_leadership_recognition": has_leadership,
            "performance_rating":  performance_rating,
            "promoted":            promoted,
            "left_company":        left_company,
        })

    return pd.DataFrame(rows)


def main():
    print("Generating employee pool (500 employees)...")
    employees = make_employee_pool(500)

    sizes = {
        "small":  500,
        "medium": 5_000,
        "large":  20_000,
    }

    for name, n in sizes.items():
        print(f"Generating awards_{name}.csv  ({n:,} records)...")
        df = generate_awards(employees, n, include_annotations=False)
        df.to_csv(OUT_DIR / f"awards_{name}.csv", index=False)

    for name in ["small", "medium"]:
        n = sizes[name]
        print(f"Generating annotated_{name}.csv ({n:,} records)...")
        df = generate_awards(employees, n, include_annotations=True)
        df.to_csv(OUT_DIR / f"annotated_{name}.csv", index=False)

    print("Saving sample_taxonomy.json...")
    with open(OUT_DIR / "sample_taxonomy.json", "w") as f:
        json.dump(TAXONOMY, f, indent=2)

    # ── Outcomes (use medium annotated for richer signal) ──────────────────────
    print("Generating outcomes.csv (500 employees with derived outcomes)...")
    annotated_medium = pd.read_csv(OUT_DIR / "annotated_medium.csv")
    outcomes_df = generate_outcomes(employees, annotated_medium)
    outcomes_df.to_csv(OUT_DIR / "outcomes.csv", index=False)

    print(f"\nAll files saved to {OUT_DIR}/")
    for p in sorted(OUT_DIR.glob("*")):
        size_kb = p.stat().st_size / 1024
        print(f"  {p.name:<35} {size_kb:>8.1f} KB")


if __name__ == "__main__":
    main()
