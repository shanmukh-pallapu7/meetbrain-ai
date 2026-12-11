import streamlit as st
from pydantic import ValidationError

from app.models import AccountCreate, AccountLogin
from app.services.auth import DuplicateEmailError, RateLimitError
from app.ui.components import render_brand


def render_auth(
    mode: str,
    auth_service,
    pages,
    on_authenticated,
    on_demo,
) -> None:
    is_signup = mode == "signup"
    auth_columns = st.columns([1, 1.8, 1])
    main = auth_columns[1]
    with main:
        render_brand()
        st.markdown(
            '<p class="mb-eyebrow">YOUR MEETING MEMORY</p>',
            unsafe_allow_html=True,
        )
        st.title("Create your account" if is_signup else "Welcome back")
        st.markdown(
            "A private place for the context behind your meetings."
            if is_signup
            else "Sign in to return to your private workspace."
        )

        with st.form(f"meetbrain-{mode}-form", clear_on_submit=False):
            name = None
            if is_signup:
                name = st.text_input(
                    "Name",
                    key="signup-name",
                    max_chars=100,
                    autocomplete="name",
                )
            email = st.text_input(
                "Email address",
                key=f"{mode}-email",
                max_chars=254,
                autocomplete="email",
            )
            password = st.text_input(
                "Password",
                key=f"{mode}-password",
                type="password",
                max_chars=128,
                autocomplete="new-password" if is_signup else "current-password",
                help="Use at least 12 characters." if is_signup else None,
            )
            confirm_password = None
            if is_signup:
                confirm_password = st.text_input(
                    "Confirm password",
                    key="signup-confirm-password",
                    type="password",
                    max_chars=128,
                    autocomplete="new-password",
                )
            submitted = st.form_submit_button(
                "Create account" if is_signup else "Sign in",
                type="primary",
                use_container_width=True,
            )

        if submitted:
            try:
                if is_signup:
                    if password != confirm_password:
                        st.error("Those passwords do not match. Please try again.")
                    else:
                        payload = AccountCreate(
                            name=name or "",
                            email=email,
                            password=password,
                        )
                        on_authenticated(
                            auth_service.create_account(
                                payload.name,
                                payload.email,
                                payload.password,
                            )
                        )
                        st.rerun()
                else:
                    payload = AccountLogin(email=email, password=password)
                    result = auth_service.authenticate(
                        payload.email, payload.password
                    )
                    if result is None:
                        st.error("Email or password is incorrect.")
                    else:
                        on_authenticated(result)
                        st.rerun()
            except DuplicateEmailError:
                st.error("An account with that email already exists.")
            except RateLimitError:
                st.error("Too many sign-in attempts. Try again in 15 minutes.")
            except ValidationError as exc:
                errors = exc.errors()
                st.error(errors[0]["msg"] if errors else "Check your details and retry.")

        st.markdown('<div class="mb-auth-divider"></div>', unsafe_allow_html=True)
        if st.button(
            "Try the recruiter demo",
            key=f"{mode}-demo",
            use_container_width=True,
        ):
            on_demo()
        if is_signup:
            st.markdown("Already have an account?")
            st.page_link(pages["login"], label="Sign in")
        else:
            st.markdown("New to MeetBrain?")
            st.page_link(pages["signup"], label="Create an account")
        st.page_link(pages["home"], label="Back to MeetBrain")
        st.caption(
            "Portfolio demonstration. Please use synthetic or non-confidential transcripts."
        )
