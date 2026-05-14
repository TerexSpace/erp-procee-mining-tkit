%% svjour3.cls — Minimal stub for local compilation
%% IMPORTANT: Replace with the official Springer svjour3.cls before submission.
%% Download from: https://www.springernature.com/gp/authors/campaigns/latex-author-support
%%
%% This stub provides just enough definitions to allow pdflatex to run
%% without errors and produce a readable draft.

\NeedsTeXFormat{LaTeX2e}
\ProvidesClass{svjour3}[2024/01/01 Minimal stub for Springer svjour3]

%% Accept all class options silently, then load article as base
\DeclareOption*{\PassOptionsToClass{\CurrentOption}{article}}
\ProcessOptions\relax
\LoadClass[10pt,a4paper]{article}

%% Standard packages
\RequirePackage{amsmath}
\RequirePackage{amssymb}
\RequirePackage{graphicx}
\RequirePackage{geometry}
\geometry{a4paper, margin=2.5cm}

%% ------------------------------------------------------------------
%% Springer-specific macros (stubs)
%% ------------------------------------------------------------------

% Journal name (stored but not used in this stub)
\newcommand{\journalname}[1]{\def\@journalname{#1}}
\journalname{Journal of Supercomputing}

% Running heads (stored, not used in article)
\newcommand{\titlerunning}[1]{\def\@titlerunning{#1}}
\newcommand{\authorrunning}[1]{\def\@authorrunning{#1}}
\titlerunning{}
\authorrunning{}

% \subtitle: appended below the main title
\newcommand{\subtitle}[1]{\def\@subtitle{#1}}
\subtitle{}

% Patch \maketitle to use subtitle
\let\svj@old@maketitle\maketitle
\renewcommand{\maketitle}{%
  \svj@old@maketitle
  \ifx\@subtitle\@empty\else
    \begin{center}\large\@subtitle\end{center}\vspace{0.5em}
  \fi
  \begin{center}\small\textit{Prepared for: \@journalname}\end{center}
  \vspace{1em}
}

% \smartqed: smart QED symbol (noop in stub)
\newcommand{\smartqed}{}

% Inside \institute: \at separates name from address; \email typesets email
\newcommand{\at}{, }
\newcommand{\email}[1]{\texttt{#1}}

% \institute: store the affiliation for output at \maketitle
% We ignore complex svjour3 formatting; just store and discard at output
\newcommand{\institute}[1]{\def\@institute{#1}}
\def\@institute{}

% \keywords: displayed as a paragraph after abstract
\newcommand{\keywords}[1]{%
  \vspace{1em}\noindent\textbf{Keywords:} #1\par
}

% \acknowledgements environment
\newenvironment{acknowledgements}{\section*{Acknowledgements}}{}

% Theorem-style environments (svjour3 defines these; re-define here)
\RequirePackage{amsthm}
\newtheorem{theorem}{Theorem}
\newtheorem{lemma}[theorem]{Lemma}
\newtheorem{corollary}[theorem]{Corollary}
\newtheorem{proposition}[theorem]{Proposition}
\theoremstyle{definition}
\newtheorem{definition}[theorem]{Definition}
\newtheorem{example}[theorem]{Example}
\theoremstyle{remark}
\newtheorem{remark}[theorem]{Remark}

% \qed in proofs
\renewcommand{\qedsymbol}{$\blacksquare$}

%% End of svjour3 stub
