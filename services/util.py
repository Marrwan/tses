import datetime
import decimal
import json
import random
import re
import string
from datetime import date
from functools import wraps
from math import ceil
from typing import Optional, TypeVar, Union
from uuid import UUID

from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.db.models import TextChoices
from django.template import Context, Template
from django.utils.crypto import get_random_string
from django.utils.text import slugify
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from accounts.models import UserTypes
from core.decorators import CustomApiPermissionRequired
from core.errors.app_errors import OperationError
from services.cache_util import CacheUtil

from services.log import AppLogger

T = TypeVar("T")


class HTTPMethods(TextChoices):
    get = "GET"
    post = "POST"
    patch = "PATCH"
    put = "PUT"
    options = "OPTIONS"
    delete = "DELETE"


class CustomAPIResponseUtil:

    def response_with_json(self, data, status_code=None):
        if not status_code:
            status_code = status.HTTP_200_OK

        if not data:
            data = {}
        elif not isinstance(data, dict):
            data = {"data": data}
    

        return Response(data, status=status_code)

    def response_with_error(self, error_list, status_code=None):
        if not status_code:
            status_code = status.HTTP_400_BAD_REQUEST

        response_errors = {"non_field_errors": []}

        def extract_errors(error_detail):
            if isinstance(error_detail, str):
                response_errors["non_field_errors"].append(error_detail)
            elif isinstance(error_detail, dict):
                for key, value in error_detail.items():
                    response_errors[key] = value if isinstance(value, list) else [value]

        if isinstance(error_list, list):
            for error in error_list:
                extract_errors(error)
        else:
            extract_errors(error_list)

        if not response_errors["non_field_errors"]:
            response_errors.pop("non_field_errors")

        return self.response_with_json(response_errors, status_code=status_code)

    def bad_request(self, message=None, data: dict = None):
        if not data:
            data = {}
        elif not isinstance(data, dict):
            data = {"data": data}

        if message:
            data["message"] = message

        return self.response_with_json(
            {"error": data}, status_code=status.HTTP_400_BAD_REQUEST
        )

    def response_with_message(self, message, status_code=status.HTTP_200_OK):
        return self.response_with_json({"message": message}, status_code=status_code)

    def validation_error(self, errors, status_code=None):
        if status_code is None:
            status_code = status.HTTP_422_UNPROCESSABLE_ENTITY

        if isinstance(errors, dict) and "error" in errors:
            nested_errors = errors.pop("error")
            errors.pop("status_code", None)
            for key, value in nested_errors.items():
                errors.update({key: [value]})
        return self.response_with_json({"errors": errors}, status_code=status_code)


class Util:
    @staticmethod
    def generate_digits(length):
        digits = "0123456789"
        code = ""
        for _ in range(length):
            code += random.choice(digits)
        return code


class DefaultPagination(PageNumberPagination):
    max_page_size = 1000
    page_size = 100
    page_query_param = "page"
    page_size_query_param = "page_size"

    def get_paginated_response(self, data):
        return Response(
            {
                "count": self.page.paginator.count,
                "next": self.get_next_link(),
                "previous": self.get_previous_link(),
                "results": data,
            }
        )
    
    def get_paginated_data(self, data):
        return {
            "count": self.page.paginator.count,
            "next": self.get_next_link(),
            "previous": self.get_previous_link(),
            "results": data,
        }


class CustomAPIRequestUtil(DefaultPagination):
    serializer_class = None

    def __init__(self, request=None):
        self.request = request
        self.current_page = 1
        self.cache_util = CacheUtil()

    @property
    def auth_user(self):
        user = self.request.user if self.request and self.request.user else None
        if isinstance(user, AnonymousUser):
            user = None
        return user

    def generate_cache_key(self, *args, **kwargs):
        return self.cache_util.generate_cache_key(*args, **kwargs)
    
    def get_cache_value_or_default(self, *args, **kwargs):
        return self.cache_util.get_cache_value_or_default(*args, **kwargs)
    
    def clear_cache(self, *cache_keys):
        return self.cache_util.clear_cache(*cache_keys)

    def get_request_filter_params(self, *additional_params):
        if additional_params is None:
            additional_params = []

        data = {}

        if not self.request:
            return data

        filter_bucket = self.request.query_params
        general_params = [
            "keyword",
            "search",
            "filter",
            "from_date",
            "to_date",
            "page",
            "page_size",
            "ordering",
            "is_active",
        ] + list(additional_params)

        for param in general_params:
            field_value = filter_bucket.get(param, None)
            if field_value is not None:
                if str(field_value).lower() in ["true", "false"]:
                    data[param] = str(filter_bucket.get(param))
                else:
                    data[param] = filter_bucket.get(param) or ""
            else:
                data[param] = None

        if data["filter"] and not data["keyword"]:
            data["keyword"] = data["filter"]
        if data["search"] and not data["keyword"]:
            data["keyword"] = data["search"]

        try:
            data["page"] = int(data.get("page") or 1)
        except Exception as e:
            AppLogger.report(e)
            data["page"] = 1

        try:
            data["page_size"] = int(data.get("page_size") or 100)
        except Exception as e:
            AppLogger.report(e)
            data["page_size"] = 100

        self.current_page = data.get("page")
        self.page_size = data.get("page_size")
        return data  # Added return

    def get_paginated_list_response(self, data, count_all):
        return self.__make_pages(self.__get_pagination_data(count_all, data))

    def fetch_list(self, filter_params):
        raise Exception("Not implemented")

    def fetch_paginated_list(self, filter_params):
        queryset = self.fetch_list(filter_params=filter_params)
        page = self.paginate_queryset(queryset, request=self.request)
        data = self.serializer_class(page, many=True).data

        return self.get_paginated_list_response(data, queryset.count())

    def __get_pagination_data(self, total, data):
        prev_page_no = int(self.current_page or 1) - 1
        last_page = ceil(total / self.page_size) if self.page_size and self.page_size > 0 else 0
        has_next_page = (
            total > 0
            and len(data) > 0
            and self.page_size is not None
            and total > ((self.page_size * prev_page_no) + len(data))
        )
        has_previous_page = (prev_page_no > 0) and self.page_size is not None and (
            total >= (self.page_size * prev_page_no)
        )

        return prev_page_no, data, total, last_page, has_next_page, has_previous_page

    def __make_pages(self, pagination_data):
        (
            prev_page_no,
            data,
            total,
            last_page,
            has_next_page,
            has_prev_page,
        ) = pagination_data

        prev_page_url = None
        next_page_url = None

        request_url = self.request.path if self.request else ""

        q_list = []
        if has_next_page or has_prev_page:
            query_list = self.request.query_params if self.request else {}
            for key in query_list:
                if key != "page":
                    q_list.append(f"{key}={query_list[key]}")

        if has_next_page:
            new_list = q_list.copy()
            current_page = self.current_page if self.current_page is not None else 1
            new_list.append("page=" + str(current_page + 1))
            q = "&".join(new_list)
            next_page_url = f"{request_url}?{q}"

        if has_prev_page:
            new_list = q_list.copy()
            current_page = self.current_page if self.current_page is not None else 1
            new_list.append("page=" + str(current_page - 1))
            q = "&".join(new_list)
            prev_page_url = f"{request_url}?{q}"

        return {
            "page_size": self.page_size,
            "current_page": (
                self.current_page if self.current_page <= last_page else last_page
            ),
            "last_page": last_page,
            "total": total,
            "next_page_url": next_page_url,
            "prev_page_url": prev_page_url,
            "data": data,
        }


class CustomApiRequestProcessorBase(
    CustomApiPermissionRequired, CustomAPIRequestUtil, CustomAPIResponseUtil
):
    permission_classes = [IsAuthenticated]

    payload = None
    serializer_class = None

    context: Union[dict, None] = None
    extra_context_data = dict()

    request_serializer_requires_many = False
    request_payload_requires_decryption = True

    response_serializer = None
    response_serializer_requires_many = False
    wrap_response_in_data_object = False

    ref_id = None
    logging_enabled = False

    @property
    def auth_user(self):
        return self.request.user if self.request and self.request.user else None

    def process_request(self, request, target_function, many=False, **extra_args):  
        self.check_required_roles_and_permissions()

        request_data = request.data


        if not self.context:
            self.context = dict()
        self.context["request"] = request
        if self.extra_context_data:
            for key, val in self.extra_context_data.items():
                self.context[key] = val

        try:
            if self.serializer_class and request.method in {
                "PUT",
                "POST",
                "DELETE",
                "GET",
                "PATCH",
            }:
                serializer = self.serializer_class(
                    data=request_data or dict(),
                    context=self.context,
                    many=self.request_serializer_requires_many,
                )
                if serializer.is_valid():
                    response_raw_data: Union[tuple, T] = target_function(
                        serializer.validated_data, **extra_args
                    )
                    return self.__handle_request_response(response_raw_data, many=many)
                else:
                    return self.validation_error(serializer.errors)

            elif self.serializer_class and request.method == "GET":
                 # Handled above
                 pass

            else:
                response_raw_data: Union[tuple, T] = target_function(**extra_args)
                return self.__handle_request_response(response_raw_data, many=many)
        except APIException as e:
            if e.status_code >= 500:
                AppLogger.report(e)
            return self.response_with_error(e.detail, status_code=e.status_code)
        except Exception as e:
            AppLogger.report(e)
            response_data = {"error": str(e), "message": "Server error"}
            return self.response_with_json(
                response_data, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    def __handle_request_response(self, response_raw_data, many=False):
        response_data, error_detail, success_status_code = None, None, None
        if isinstance(response_raw_data, tuple):
            if len(response_raw_data) == 3:
                 response_data, error_detail, success_status_code = response_raw_data
            else:
                 response_data, error_detail = response_raw_data
        else:
            response_data = response_raw_data

        if error_detail:
            status_code = None
            if isinstance(error_detail, OperationError):
                status_code = error_detail.get_status_code()
                error_detail = error_detail.get_message()

            return self.response_with_error(error_detail, status_code=status_code)

        if self.response_serializer is not None:
            response_data = self.response_serializer(
                response_data, many=many or self.response_serializer_requires_many
            ).data

        if self.wrap_response_in_data_object:
            response_data = {"data": response_data}

        return self.response_with_json(response_data, status_code=success_status_code)
