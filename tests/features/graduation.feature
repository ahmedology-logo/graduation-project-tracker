Feature: Graduation project workflow
  Students form a team, a doctor supervises, and milestones get reviewed.

  # ---- طالب 1
  Scenario: Student logs in with a valid ID
    Given I am not logged in
    When I log in as "S1001"
    Then I land on the student dashboard

  Scenario: Unknown ID is rejected
    Given I am not logged in
    When I log in as "X999"
    Then I see a login error

  # ---- طالب 2
  Scenario: Student submits a supervision request
    Given I am logged in as "S1001"
    When I request supervision from "D01" with teammate "S1002" for project "نظام حجز"
    Then the project "نظام حجز" is pending
    And "D01" has a new notification

  # ---- طالب 3
  Scenario: Doctor accepts a supervision request
    Given a pending project with "S1001" and "S1002" supervised by "D01"
    When "D01" accepts the request
    Then the project is approved
    And it has 5 milestones

  # ---- طالب 4
  Scenario: Doctor approves a submitted milestone
    Given an approved project with "S1001" and "S1002" supervised by "D01"
    When "S1001" submits the first milestone
    And "D01" approves the first milestone
    Then the project progress is 20 percent

  # ---- طالب 5
  Scenario: Doctor locks the final grade
    Given an approved project with "S1001" and "S1002" supervised by "D01"
    When "D01" grades the project 92 and locks it
    Then the project grade is 92 and locked
    And "S1001" has a notification mentioning "92/100"
